"""CyVerse-only replay; pass the new run's mounted private output directory."""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import zipfile

D = Path(sys.argv[1]).resolve()
assert D.name == 'rfc6455-summarizer-01' and not (D / 'started.json').exists()
P = D.parent
R = Path(tempfile.mkdtemp(prefix='edith-rfc-'))
SHA = 'ab27b9bfa375a178d6cba48f3ad892b94b7739659dcc7aae8058ce0ffed6b328'
Q = ('Write six short bullets for implementers about WebSocket handshake success status, client masking, '
     'server masking, control-frame payload limit, control-frame fragmentation and the close-response obligation.')
def digest(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda: f.read(4 << 20), b''):
            h.update(b)
    return h.hexdigest()
def save(n, obj):
    data = json.dumps(obj, ensure_ascii=False, indent=2).encode()
    with (D / n).open('xb') as f:
        f.write(data)
    assert (D / n).read_bytes() == data
    print(n, flush=True)
def unpack(tag):
    dst = R / tag
    dst.mkdir()
    with zipfile.ZipFile(D / (tag + '.zip')) as z:
        for name in z.namelist():
            assert name.startswith(('edith/', 'tests/')) and name.endswith('.py') and '..' not in name
        z.extractall(dst)
    return dst
def test(tag, path):
    args = [sys.executable, '-m', 'pytest', '-q', 'tests/edith/test_no_document_evidence.py']
    env = {**os.environ, 'PYTEST_DISABLE_PLUGIN_AUTOLOAD':'1', 'PYTHONPATH':str(path)}
    res = subprocess.run(args, cwd=path, env=env, capture_output=True, text=True, timeout=25)
    save(tag+'-tests.json', dict(code=res.returncode, output=(res.stdout+res.stderr)[-12000:]))
    assert res.returncode == (1 if tag=='before' else 0), res.stdout+res.stderr
    if tag=='before': assert 'synthesis called without evidence' in res.stdout
def req(ep, x=None):
    request = urllib.request.Request('http://'+host+'/api/'+ep, data=None if x is None else json.dumps(x).encode(),
                                     headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(request, timeout=100) as f: return json.load(f)
def load_file(p):
    spec = importlib.util.spec_from_file_location('probe_'+p.parent.parent.name, p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
def study(mod, arm, forced, query=Q):
    rows, events, parts = [], [], []
    class Engine:
        def context_window(self): return 8192
        def count_tokens(self, messages): return len(tok.encode(prompt(messages), add_special_tokens=False).ids)
        def stream(self, messages, **opt):
            p = prompt(messages)
            message = messages[-1].content
            stage = re.search(r'\n(SOURCE|SHORT|FINAL|FORMAT|FOCUSED|FOLLOWUP|BRIEF_NOTES|RECOVER)\n',message)[1]
            if stage=='SOURCE': parts.append(message.split('\nSOURCE\n',1)[1])
            if forced and stage=='SOURCE':
                rows.append(dict(stage=stage, injected=True, text='NONE'))
                yield 'NONE'
                return
            body = dict(model=name, prompt=p, raw=True, stream=False, options=dict(num_ctx=8192, num_gpu=99,
                        temperature=opt['temperature'],top_p=opt['top_p'],num_predict=opt['max_tokens'],seed=1701))
            if 'response_format' in opt: body['format']=opt['response_format']['json_schema']['schema']
            t=time.monotonic()
            z=req('generate',body)
            rows.append(dict(stage=stage, injected=False, sha=hashlib.sha256(p.encode()).hexdigest(),
                             text=z['response'], finish=z['done_reason'], tokens=z.get('prompt_eval_count'),
                             seconds=round(time.monotonic()-t,3)))
            print(arm, stage, z['done_reason'], flush=True)
            assert z['done_reason']=='stop' and z.get('done') and z.get('prompt_eval_count',0)+z.get('eval_count',0)<=8192
            yield z['response']
    start=time.monotonic()
    error=None
    try:
        for event in mod.analyze(Engine(), source, query, coverage='complete', cancelled=threading.Event()):
            events.append(event)
    except Exception as exc: error=repr(exc)
    save(arm+'.json',dict(query=query, map_injected=forced, error=error, seconds=round(time.monotonic()-start,3),
         coverage_exact=''.join(parts)==source, chars=sum(map(len,parts)), source_sha=raw_sha,
         code_sha=digest(Path(mod.__file__)), rows=rows, events=events))
def prompt(messages):
    return ''.join('<|im_start|>'+m.role+'\n'+m.content+'<|im_end|>\n' for m in messages)+'<|im_start|>assistant\n<think>\n\n</think>\n\n'

save('started.json',dict(query=Q,hardware=subprocess.check_output(['nvidia-smi','--query-gpu=name','--format=csv,noheader'],text=True).strip()))
old=unpack('before')
test('before',old)
src=R/'stock.gguf'
shutil.copyfile(P/'Qwen3-4B-Q4_K_M.gguf',src)
assert digest(src)==SHA
archive=P/'head24-longdocs-01'
raw=(archive/'rfc6455-source.txt').read_bytes()
raw_sha=hashlib.sha256(raw).hexdigest()
assert raw_sha==json.loads((archive/'beyond-context.json').read_text())['source_sha'] and len(raw)==162067
source=raw.decode('utf-8-sig')
from huggingface_hub import hf_hub_download
from tokenizers import Tokenizer
tok=Tokenizer.from_file(hf_hub_download('Qwen/Qwen3-4B','tokenizer.json'))
assert len(tok.encode(source,add_special_tokens=False).ids)==39949
sys.path.insert(0,str(old))
before=load_file(old/'edith/document_analysis.py')
with socket.socket() as s:
    s.bind(('127.0.0.1',0))
    host='127.0.0.1:'+str(s.getsockname()[1])
env={**os.environ,'OLLAMA_HOST':host,'OLLAMA_NO_CLOUD':'1','OLLAMA_MODELS':str(R/'models'),'OLLAMA_NUM_PARALLEL':'1'}
name='edith-rfc-stock'
log=(R/'ollama.log').open('xb')
svc=subprocess.Popen(['ollama','serve'],env=env,stdout=log,stderr=subprocess.STDOUT)
try:
    for _ in range(60):
        try: req('version'); break
        except OSError: time.sleep(.4)
    else: raise RuntimeError('server startup failed')
    mf=R/'Modelfile';mf.write_text('FROM '+str(src)+'\n')
    subprocess.run(['ollama','create',name,'-f',str(mf)],env=env,check=True,stdout=log,stderr=subprocess.STDOUT,timeout=90)
    req('generate',dict(model=name,prompt='OK',raw=True,stream=False,options=dict(num_ctx=8192,num_gpu=99,num_predict=2)))
    ps=req('ps')['models']
    assert len(ps)==1 and ps[0]['size_vram']>1_000_000_000
    save('model.json',dict(sha=SHA,source_sha=raw_sha,vram_bytes=ps[0]['size_vram'],context=8192,source_tokens=39949))
    study(before,'old-forced',True)
    for _ in range(180):
        if (D/'after.zip').is_file(): break
        time.sleep(1)
    new=unpack('after')
    test('after',new)
    after=load_file(new/'edith/document_analysis.py')
    study(after,'fixed-forced',True)
    study(after,'fixed-absent',True,'Summarize the cobalt marmalade registration tax.')
    study(after,'fixed-natural',False)
    study(before,'old-natural',False)
finally:
    try: req('generate',dict(model=name,keep_alive=0,stream=False))
    except OSError: pass
    svc.terminate()
    try: svc.wait(timeout=12)
    except subprocess.TimeoutExpired: svc.kill();svc.wait(5)
    log.close()
    idle=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()
    save('shutdown.json',dict(idle=idle,truncation='truncating input prompt' in (R/'ollama.log').read_text(errors='replace').lower(),
                              files={p.name:digest(p) for p in D.glob('*.json')}))
