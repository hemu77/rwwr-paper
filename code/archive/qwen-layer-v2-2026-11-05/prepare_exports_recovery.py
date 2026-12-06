"""Merge into NEW research files, then build matched Q4_K_M exports. Never install."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import time

from trial import verify_parent, digest, write_json

COMMIT='a01dff908b9c9311d7af316bba3c918063749bd0'
DEADLINE=None


def command(args,log,timeout):
    if DEADLINE is not None:
        timeout=min(timeout,DEADLINE-time.monotonic())
        if timeout<1:raise TimeoutError('Export deadline exhausted')
    with log.open('x',encoding='utf-8') as f:
        subprocess.run(args,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=timeout)


def verify_lineage(root):
    parent=root/'parent';run=root/'run02'
    status=json.loads((run/'completion.json').read_text())
    if not status['complete'] or not status['parent_unchanged']:raise ValueError('Completed intact experiment required')
    protocol=json.loads((run/'protocol.json').read_text())
    if digest(run/'adapter/adapter_model.safetensors')!=status['adapter_sha256']:raise ValueError('Adapter changed after training')
    if verify_parent(parent)!=protocol['parent_identity']:raise ValueError('Not the inspected parent')
    config=json.loads((run/'adapter/adapter_config.json').read_text())
    if not(config['r']==8 and config['lora_alpha']==16 and set(config['target_modules'])=={'q_proj','v_proj'}
            and config['bias']=='none' and config['task_type']=='CAUSAL_LM'):
        raise ValueError('Unexpected adapter configuration')
    return {'adapter_sha256':status['adapter_sha256'],'adapter_config_sha256':digest(run/'adapter/adapter_config.json')}


def main(a):
    global DEADLINE
    DEADLINE=time.monotonic()+2400
    root=Path(a.root).resolve();parent=root/'parent';run=root/'run02';out=root/'exports-v2'
    lineage=verify_lineage(root)
    # Honour the requested 64 GiB scratch cap, not the shared host's apparently free terabytes.
    seen=set();used=0
    for p in root.parent.rglob('*'):
        if p.is_symlink() or not p.is_file():continue
        s=p.stat();key=(s.st_dev,s.st_ino)
        if key not in seen:used+=s.st_size;seen.add(key)
    required=34*2**30
    if used+required>60*2**30:raise ValueError('Insufficient bounded scratch headroom')
    mem=Path('/sys/fs/cgroup/memory.max').read_text().strip()
    if mem!='max' and int(mem)<14*2**30:raise ValueError('CPU merge needs at least 14 GiB allocation; fit is still measured')
    resume=getattr(a,'resume',False)
    if resume:
        status=json.loads((out/'final-status.json').read_text())
        if status['state']!='failed' or 'TimeoutExpired' not in (status['error'] or ''):
            raise ValueError('Only the observed timed-out export can resume')
        if (out/'manifest.json').exists() or list(out.glob('*.gguf')):
            raise ValueError('Do not overwrite any completed or partial GGUF')
        if (out/'failed-build-status.json').exists():raise ValueError('Recovery already attempted')
        write_json(out/'failed-build-status.json',status)
        merged=root/'merged-v2'
        merged_lineage=json.loads((merged/'research-lineage.json').read_text())
        if merged_lineage['parent']!=verify_parent(parent):raise ValueError('Merged parent mismatch')
        if merged_lineage['adapter_sha256']!=lineage['adapter_sha256']:
            raise ValueError('Merged adapter mismatch')
        for name,sha in merged_lineage['files'].items():
            if Path(name).name!=name or digest(merged/name)!=sha:raise ValueError('Merged checkpoint changed')
    else:
        out.mkdir(exist_ok=False)
        write_json(out/'initial-status.json',{'state':'incomplete','production_ready':False})
    before=verify_parent(parent)
    write_json(out/('resource-preflight-resume.json' if resume else 'resource-preflight.json'),{'used_bytes_deduplicated':used,'additional_budget_bytes':required,
        'requested_disk_cap_bytes':64*2**30,'memory_limit':mem,'outer_process_group_watchdog_required':True})
    (out/'WARNING.txt').write_text('EXPERIMENTAL RESEARCH ONLY. Not approved for production or public release.\n'
        'Matched pinned Qwen parent plus fresh LoRA. Read research gate and retention limits before any use.\n')
    # Each heavy phase is a separate process so CPU/GPU memory is returned before the next phase.
    cpp=root/'llama.cpp'
    if not resume:
        command([a.python,__file__,'--root',str(root),'--python',a.python,'--merge-only'],out/'merge.log',900)
        command(['git','clone','--filter=blob:none','--no-checkout','https://github.com/ggml-org/llama.cpp.git',str(cpp)],out/'clone.log',180)
        command(['git','-C',str(cpp),'checkout',COMMIT],out/'checkout.log',180)
    actual=subprocess.check_output(['git','-C',str(cpp),'rev-parse','HEAD'],text=True).strip()
    if actual!=COMMIT:raise ValueError('Converter lineage mismatch')
    cmake=str(Path(a.python).parent/'cmake')
    if not resume:
        command([cmake,'-S',str(cpp),'-B',str(cpp/'build'),'-G','Ninja','-DGGML_CUDA=ON',
            '-DCMAKE_MAKE_PROGRAM='+str(Path(a.python).parent/'ninja'),
            '-DCMAKE_CUDA_ARCHITECTURES=86','-DLLAMA_CURL=OFF','-DLLAMA_BUILD_TESTS=OFF'],out/'configure.log',180)
    command([cmake,'--build',str(cpp/'build'),'--config','Release','-j','4' if resume else '2',
        '--target','llama-quantize','llama-server'],out/('build-resume.log' if resume else 'build.log'),900 if resume else 1200)
    command([a.python,'-m','venv','--system-site-packages',str(out/'conversion-venv')],out/'convert-env.log',60)
    convertpy=str(out/'conversion-venv/bin/python')
    command([convertpy,'-m','pip','install','transformers==4.51.3','sentencepiece','protobuf','safetensors','gguf'],out/'convert-deps.log',180)
    (out/'conversion-packages.txt').write_text(subprocess.check_output([convertpy,'-m','pip','freeze'],text=True))
    quant=cpp/'build/bin/llama-quantize'
    for label,source in [('stock',parent),('candidate',root/'merged-v2')]:
        f16=out/f'{label}-f16.gguf';q4=out/f'{label}-Q4_K_M.gguf'
        command([convertpy,str(cpp/'convert_hf_to_gguf.py'),str(source),'--outfile',str(f16),'--outtype','f16'],out/f'{label}-convert.log',600)
        command([str(quant),str(f16),str(q4),'Q4_K_M','4'],out/f'{label}-quantize.log',600)
    expected={f'{label}-{kind}.gguf' for label in ['stock','candidate'] for kind in ['f16','Q4_K_M']}
    if {p.name for p in out.glob('*.gguf')}!=expected:raise ValueError('Incomplete GGUF set')
    sys.path.insert(0,str(cpp/'gguf-py'))
    import gguf
    if not Path(gguf.__file__).resolve().is_relative_to(cpp/'gguf-py'):raise ValueError('Use the pinned GGUF reader')
    GGUFReader=gguf.GGUFReader
    shapes={}
    for name in sorted(expected):
        reader=GGUFReader(str(out/name)); shapes[name]={t.name:list(map(int,t.shape)) for t in reader.tensors}
        if len(shapes[name])<398 or (out/name).stat().st_size<2_000_000_000:raise ValueError('Invalid/incomplete model export')
    if any(s!=shapes['stock-f16.gguf'] for s in shapes.values()):raise ValueError('GGUF tensor shape mismatch')
    files={p.name:{'bytes':p.stat().st_size,'sha256':digest(p)} for p in out.glob('*.gguf')}
    unchanged=verify_parent(parent)==before
    write_json(out/'manifest.json',{'parent_unchanged':unchanged,'llama_commit':COMMIT,'files':files,
        **lineage,'converter_sha256':digest(cpp/'convert_hf_to_gguf.py'),'quantizer_sha256':digest(quant),
        'build_config_sha256':digest(cpp/'build/CMakeCache.txt'),'tensor_count':len(shapes['stock-f16.gguf']),
        'complete':True,'production_ready':False,
        'behavior_validation':'pending','method':'merge LoRA into original F16 parent, then llama.cpp Q4_K_M'})
    if not unchanged:raise ValueError('Parent changed')
    print('EXPORTS_COMPLETE',json.dumps(files),flush=True)


def merge(a):
    import torch
    from transformers import AutoModelForCausalLM,AutoTokenizer
    from peft import PeftModel
    root=Path(a.root).resolve();parent=root/'parent';out=root/'merged-v2'
    if out.exists():raise ValueError('Never overwrite merged checkpoints')
    verify_lineage(root)
    before=verify_parent(parent)
    model=AutoModelForCausalLM.from_pretrained(parent,local_files_only=True,trust_remote_code=False,use_safetensors=True,
        torch_dtype=torch.float16,device_map={'':'cpu'},low_cpu_mem_usage=True)
    model=PeftModel.from_pretrained(model,root/'run02/adapter',is_trainable=False,local_files_only=True)
    model=model.merge_and_unload(safe_merge=True)
    if any('lora_' in n for n,_ in model.named_parameters()):raise ValueError('Unmerged adapter')
    if not all(bool(torch.isfinite(p).all()) for p in model.parameters()):raise ValueError('Nonfinite merged weights')
    model.save_pretrained(out,safe_serialization=True,max_shard_size='1GB')
    AutoTokenizer.from_pretrained(parent,local_files_only=True).save_pretrained(out)
    if verify_parent(parent)!=before:raise ValueError('Parent changed during merge')
    write_json(out/'research-lineage.json',{'parent':before,'adapter_sha256':digest(root/'run02/adapter/adapter_model.safetensors'),
        'files':{p.name:digest(p) for p in out.iterdir() if p.is_file()},'production_ready':False})
    print('MERGED_NEW_COPY',out,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--python',required=True)
    p.add_argument('--merge-only',action='store_true');p.add_argument('--resume',action='store_true');a=p.parse_args()
    state='failed';error=None
    try:
        merge(a) if a.merge_only else main(a);state='complete'
    except BaseException as exc:
        error=f'{type(exc).__name__}: {exc}';raise
    finally:
        if not a.merge_only:
            out=Path(a.root)/'exports-v2'
            if out.is_dir():
                try:verify_parent(Path(a.root)/'parent');unchanged=True
                except Exception:unchanged=False
                write_json(out/('recovery-final-status.json' if a.resume else 'final-status.json'),{'state':state if unchanged else 'failed','error':error,
                    'parent_valid':unchanged,'production_ready':False})
