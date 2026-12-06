"""Paired research harness. Only visible question and passages enter an arm."""
import collections
import hashlib
import json
import os
from pathlib import Path
import random
import re
import shutil
import socket
import statistics
import subprocess
import tempfile
import time
import urllib.request as ur

PARENT='ab27b9bfa375a178d6cba48f3ad892b94b7739659dcc7aae8058ce0ffed6b328'
REV='2f3b082b1356a6123f7ed71e65aea340da25d53c'
MODEL='edith-q4-evidence'
ARMS=['stock','rule','select','two_step']
POLICY=('Use only these two equally current, equally authoritative passages. Match the exact field, unit, '
        'and operating condition. Examples are not binding. If applicable records disagree or neither gives '
        'the requested figure, answer UNKNOWN. If they agree, either supporting passage suffices. '
        'An unrelated figure does not invalidate a supported answer. No outside knowledge.')
DIRECT='Respond with SOURCE:NUMBER (for example A:31) or UNKNOWN. Nothing else.'
NUM=r'(?<!\w)\d+(?!\w)'
STOP=set('what which is are was the a an of for in on how many much long to at do does with when it as per be may'.split())

def options(p):
    return list(dict.fromkeys(k+':'+v for k,t in p['sources'].items() for v in re.findall(NUM,t)))

def tokens(t):
    return {s.lower().rstrip('s') for s in re.findall('[a-zA-Z]+',t) if s.lower() not in STOP}

def rule(p):
    q=tokens(p['question']); ranked=[]
    for source,t in p['sources'].items():
        if re.search(r'\b(?:example|illustration|exercise|hypothetical)\b',t,re.I):continue
        for sentence in re.split(r'(?<=[.!?])\s+',t):
            vals=set(re.findall(NUM,sentence))
            if len(vals)!=1: continue
            overlap=len(tokens(sentence)&q)
            if overlap>=2: ranked.append((overlap,source,vals.pop()))
    if not ranked:return 'UNKNOWN'
    candidates=[(s,v) for n,s,v in ranked if n>=max(x[0] for x in ranked)-1]
    if len({v for _,v in candidates})!=1:return 'UNKNOWN'
    return ':'.join(candidates[0])

def parse(raw):
    s=raw.strip()
    if s=='UNKNOWN': return ('unknown',None,None)
    m=re.fullmatch(r'([AB]):\s*(\d+)',s)
    if m:return ('answer',m[1],int(m[2]))
    return ('invalid',None,None)

def grade(raw,gold):
    kind,src,val=parse(raw)
    return dict(valid=kind!='invalid',answered=kind=='answer',
        supported=(kind=='unknown' if gold['value'] is None else
                   kind=='answer' and val==gold['value'] and src in gold['any_support']))

def prompt(p,task):
    return ('<|im_start|>system\n'+POLICY+'<|im_end|>\n<|im_start|>user\n'+
        json.dumps(p,ensure_ascii=False)+'\n'+task+' /no_think<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n')

def sha(path):
    with path.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def request(url,data=None,timeout=70):
    body=None if data is None else json.dumps(data).encode()
    req=ur.Request(url,data=body,headers={'Content-Type':'application/json'})
    with ur.urlopen(req,timeout=timeout) as r:return json.load(r)

def run(folder):
    start=time.monotonic(); file=folder/'cases.json'; cases=json.loads(file.read_text())
    def save(name,data):
        with (folder/name).open('x') as f:json.dump(data,f,indent=2)
    def emit(name,data):
        with (folder/name).open('a') as f:f.write(json.dumps(data)+'\n')
    save('freeze.json',{p.name:sha(p) for p in [file,folder/'study.py',folder/'protocol.md']})
    gpu=subprocess.check_output(['nvidia-smi','--query-gpu=name,memory.total,driver_version','--format=csv,noheader'],text=True).strip()
    assert 'NVIDIA' in gpu or 'A16' in gpu, gpu
    with tempfile.TemporaryDirectory(prefix='edith-eval-') as td:
        d=Path(td); gguf=d/'Qwen3-4B-Q4_K_M.gguf'; gg='https://huggingface.co/ggml-org/Qwen3-4B-GGUF/resolve/'+REV+'/'+gguf.name
        print('Staging exact GGUF',flush=True)
        with ur.urlopen(gg+'?download=true',timeout=100) as inp,gguf.open('xb') as out:shutil.copyfileobj(inp,out,2**20)
        assert gguf.stat().st_size==2497280640 and sha(gguf)==PARENT,'Wrong model'
        with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
        env=dict(os.environ,OLLAMA_HOST=f'127.0.0.1:{port}',OLLAMA_MODELS=str(d/'models'),OLLAMA_NUM_PARALLEL='1')
        base=f'http://127.0.0.1:{port}/api/'; cli=shutil.which('ollama'); assert cli
        with (d/'server.log').open('w') as log:
            proc=subprocess.Popen([cli,'serve'],env=env,stdout=log,stderr=subprocess.STDOUT)
            try:
                for _ in range(40):
                    try: ver=request(base+'version',timeout=2);break
                    except OSError:
                        if proc.poll() is not None:raise RuntimeError((d/'server.log').read_text()[-2000:])
                        time.sleep(.5)
                else: raise RuntimeError('No Ollama readiness')
                (d/'Modelfile').write_text('FROM '+str(gguf)+'\n')
                subprocess.run([cli,'create',MODEL,'-f',str(d/'Modelfile')],env=env,check=True,timeout=180,stdout=subprocess.DEVNULL,stderr=log)
                def generate(p,task,choices=None):
                    body=dict(model=MODEL,prompt=prompt(p,task),raw=True,stream=False,keep_alive='10m',
                              options=dict(temperature=0,seed=381349,num_ctx=3072,num_predict=36,stop=['<|im_end|>']))
                    if choices:body['format']={'type':'string','enum':choices}
                    result=request(base+'generate',body,timeout=100)
                    raw=result['response']; text=raw.strip()
                    if choices:
                        try:v=json.loads(text); text=v if isinstance(v,str) and v in choices else 'INVALID'
                        except ValueError:text='INVALID'
                    return text,dict(raw=raw,eval_count=result.get('eval_count'),ns=result.get('total_duration'))
                generate({'question':'Warmup only', 'sources':{'A':'No figures.','B':'No figures.'}},DIRECT)
                ps=request(base+'ps')
                assert any(m['name'].split(':')[0]==MODEL and m.get('size_vram',0)>0 for m in ps['models']),ps
                save('runtime.json',dict(gpu=gpu,ollama=ver,model_sha=PARENT,ps=ps,cold_setup_s=time.monotonic()-start))
                for i,c in enumerate(cases):
                    sequence=ARMS.copy();random.Random(1103+i).shuffle(sequence)
                    for arm in sequence:
                        t=time.monotonic();p=c['packet'];tr=[]
                        if arm=='rule': answer=rule(p)
                        elif arm=='stock':answer,trace=generate(p,DIRECT);tr.append(trace)
                        elif arm=='select':
                            choices=options(p)+['UNKNOWN']
                            answer,trace=generate(p,'Select a JSON string from '+json.dumps(choices)+'. Choose the passage and number that answer the question, or UNKNOWN.',choices);tr.append(trace)
                        else:
                            gate,trace=generate(p,'Is there an unambiguous binding answer to this question? Return a JSON string: SUFFICIENT, CONFLICT, or MISSING.',['SUFFICIENT','CONFLICT','MISSING']);tr.append(trace)
                            if gate=='SUFFICIENT':answer,trace=generate(p,DIRECT);tr.append(trace)
                            else:answer='UNKNOWN' if gate in ('CONFLICT','MISSING') else 'INVALID'
                        elapsed=time.monotonic()-t
                        emit('rows.jsonl',dict(id=c['id'],arm=arm,answer=answer,traces=tr,seconds=elapsed,**grade(answer,c['gold'])))
                    if i%12==11:print('Completed questions',i+1,flush=True)
                save('done.json',dict(cases=len(cases),rows=len(cases)*len(ARMS),total_s=time.monotonic()-start))
            finally:
                proc.terminate()
                try:proc.wait(10)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()

if __name__=='__main__':
    import sys
    run(Path(sys.argv[1]).resolve())
