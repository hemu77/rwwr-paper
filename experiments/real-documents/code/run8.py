"""Stronger prompts. python run8.py GPU reader...  Append-only and resumable by request id."""
import json,os,sys,time,hashlib,subprocess as sp,urllib.request
w=open('FREEZE8.sha256').read().split()
for h,f in zip(w[::2],w[1::2]):assert hashlib.sha256(open(f,'rb').read()).hexdigest()==h,f
import core as C,core8 as G
src=open('run.py').read();ns={'__name__':'runlib'};exec(src[:src.index('items=json')]+src[src.index('def body'):src.index('def lane')],ns);collect,S=ns['collect'],ns['S']
D=json.load(open('docs.json'));os.makedirs('raw8',exist_ok=True);os.makedirs('logs',exist_ok=True)
def go(gpu,readers):
    for r in readers:
        port=18400+gpu;cmd=[S+'/llama/build/bin/llama-server','-m',f'{S}/models/{r}.gguf','--alias',r,'--host','127.0.0.1','--port',str(port),'-ngl','99','-c','16384' if r=='qwen3-14b' else '32768','-np','4','--jinja','--no-webui','--device','CUDA0','--reasoning','off','--cache-ram','0']
        with open(f'logs/eight-{r}-{int(time.time())}.log','w') as lg:
            p=sp.Popen(cmd,env={**os.environ,'CUDA_VISIBLE_DEVICES':str(gpu)},stdout=lg,stderr=sp.STDOUT)
            try:
                for _ in range(400):
                    if p.poll() is not None:raise RuntimeError('server died '+r)
                    try:
                        if json.loads(urllib.request.urlopen(f'http://127.0.0.1:{port}/health',timeout=3).read()).get('status')=='ok':break
                    except OSError:pass
                    time.sleep(1)
                d={C.sha(x)[:24]:x for x in (G.answer(e,q,p1,a) for e in D for q in e['questions'] for p1,a in G.ARMS)}
                collect(r,[dict(id=i,**d[i]) for i in sorted(d)],f'raw8/{r}.jsonl',port)
            finally:p.terminate();p.wait()
if __name__=='__main__':go(int(sys.argv[1]),sys.argv[2:]);print('DONE8',flush=True)
