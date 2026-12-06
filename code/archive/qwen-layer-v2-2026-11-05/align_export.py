"""Create a NEW q/v-only export; preserve original merge artifacts and hashes."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import numpy as np

def digest(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def payload(t):return hashlib.sha256(t.data).hexdigest()

def compatible(a,b):
    if a.name!=b.name or a.tensor_type!=b.tensor_type or not np.array_equal(a.shape,b.shape) or a.data.nbytes!=b.data.nbytes:
        raise ValueError('Tensor representation mismatch: '+a.name)

def main(root):
    root=Path(root).resolve();old=root/'exports-v2';out=root/'exports-aligned'
    original=json.loads((old/'manifest.json').read_text())
    if out.exists() or not original['complete'] or not original['parent_unchanged']:raise ValueError('Fresh, verified lineage required')
    for name,meta in original['files'].items():
        if Path(name).name!=name or digest(old/name)!=meta['sha256']:raise ValueError('Original export changed')
    seen=set();used=0
    for p in root.parent.rglob('*'):
        if p.is_symlink() or not p.is_file():continue
        s=p.stat();key=(s.st_dev,s.st_ino)
        if key not in seen:used+=s.st_size;seen.add(key)
    if used+11*2**30>64*2**30:raise ValueError('64 GiB allocation budget insufficient for separate copy')
    sys.path.insert(0,str(root/'llama.cpp/gguf-py'));import gguf
    if not Path(gguf.__file__).resolve().is_relative_to(root/'llama.cpp/gguf-py'):raise ValueError('Wrong GGUF reader')
    stock=gguf.GGUFReader(str(old/'stock-f16.gguf'));candidate=gguf.GGUFReader(str(old/'candidate-f16.gguf'))
    metadata=[k for k in stock.fields if k.startswith(('tokenizer.','qwen3.')) or k=='general.architecture']
    for key in metadata:
        if key not in candidate.fields or [p.tobytes() for p in stock.fields[key].parts]!=[p.tobytes() for p in candidate.fields[key].parts]:
            raise ValueError('Architecture/tokenizer metadata mismatch: '+key)
    st={t.name:t for t in stock.tensors};ct={t.name:t for t in candidate.tensors}
    if st.keys()!=ct.keys() or len(st)!=398:raise ValueError('Inventory mismatch')
    changes=[];qv={}
    for name,a in st.items():
        b=ct[name];compatible(a,b)
        if re.fullmatch(r'blk\.\d+\.attn_[qv]\.weight',name):qv[name]=payload(b);continue
        if payload(a)!=payload(b):
            if 'norm.weight' not in name or a.data.dtype!=np.float32 or len(a.shape)!=1:
                raise ValueError('Unexplained non-normalization change: '+name)
            if not np.array_equal(a.data.astype(np.float16).astype(np.float32),b.data):
                raise ValueError('Non-target difference not explained by F16 rounding: '+name)
            changes.append({'tensor':name,'stock_sha256':payload(a),'original_candidate_sha256':payload(b),
                            'max_abs_difference':float(np.max(np.abs(a.data-b.data)))})
    if len(qv)!=72:raise ValueError('Expected 72 preserved learned tensors')
    out.mkdir()
    for suffix in ['f16','Q4_K_M']:os.link(old/f'stock-{suffix}.gguf',out/f'stock-{suffix}.gguf')
    shutil.copyfile(old/'candidate-f16.gguf',out/'candidate-f16.gguf')
    if os.path.samefile(old/'candidate-f16.gguf',out/'candidate-f16.gguf'):raise ValueError('Candidate copy aliases original')
    aligned=gguf.GGUFReader(str(out/'candidate-f16.gguf'),mode='r+')
    for tensor in aligned.tensors:
        if tensor.name not in qv:tensor.data[:]=st[tensor.name].data
    aligned.data.flush()
    for tensor in aligned.tensors:
        expected=qv.get(tensor.name,payload(st[tensor.name]))
        if payload(tensor)!=expected:raise ValueError('Payload preservation failure')
    del aligned
    reopened=gguf.GGUFReader(str(out/'candidate-f16.gguf'))
    for tensor in reopened.tensors:
        if payload(tensor)!=qv.get(tensor.name,payload(st[tensor.name])):raise ValueError('Persisted alignment differs')
    del reopened
    quant=root/'llama.cpp/build/bin/llama-quantize'
    if digest(quant)!=original['quantizer_sha256']:raise ValueError('Quantizer changed')
    cmd=[str(quant),str(out/'candidate-f16.gguf'),str(out/'candidate-Q4_K_M.gguf'),'Q4_K_M','4']
    with (out/'quantize.log').open('x') as log:subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=300)
    files={p.name:{'bytes':p.stat().st_size,'sha256':digest(p)} for p in out.glob('*.gguf')}
    manifest={**original,'files':files,'method':'stock-preserving-qv-aligned: restore non-target norm payloads after F16 merge, then quantize',
        'original_export_manifest_sha256':digest(old/'manifest.json'),'original_exports':original['files'],
        'restored_tensors':changes,'preserved_qv_sha256':qv,'metadata_parity_keys':metadata,'quantize_command':cmd,'scratch_used_before':used,
        'production_ready':False,'behavior_validation':'pending'}
    for name,meta in original['files'].items():
        if digest(old/name)!=meta['sha256']:raise ValueError('Original export modified')
    with (out/'manifest.json').open('x') as f:json.dump(manifest,f,indent=2)
    print('ALIGNED_EXPORT',json.dumps({'restored_count':len(changes),'changes':changes,'files':files}),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);main(p.parse_args().root)
