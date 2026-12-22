"""Two-GPU runner. Append-only, resumable by request id."""
import json,sys,os,time,subprocess as sp,http.client,threading,urllib.request,re
from concurrent.futures import ThreadPoolExecutor,wait,FIRST_COMPLETED
import core as C
S='/tmp/sq/stack';OUT='raw';os.makedirs(OUT,exist_ok=True);os.makedirs('logs',exist_ok=True)
items=json.load(open('items.json'));dev=json.load(open('dev.json'))
J,L=C.jobs(items);CH={l[4] for l in L if l[1]=='check'}
DJ,_=C.jobs(dev)
def body(j,r):
    b={'model':r,'messages':j['messages'],'temperature':0,'seed':412,'stream':False,'max_tokens':160}
    if r.startswith('qwen'):b['chat_template_kwargs']={'enable_thinking':False}
    if j['schema']:b['response_format']={'type':'json_schema','json_schema':{'name':'answer_record','strict':True,'schema':j['schema']}}
    return b
T=threading.local()
def send(port,r,j):
    data=C.enc(body(j,r)).encode();errs=0
    while True:
        try:
            if not getattr(T,'c',None):T.c=http.client.HTTPConnection('127.0.0.1',port,timeout=300)
            t0=time.time();T.c.request('POST','/v1/chat/completions',data,{'Content-Type':'application/json'});q=T.c.getresponse();x=q.read()
            if q.status!=200:raise ConnectionError(f'{q.status} {x[:200]}')
            y=json.loads(x);c=y['choices'][0];m=c['message']
            return dict(id=j['id'],raw=m['content'],stop=c['finish_reason'],reasoning=m.get('reasoning_content'),usage=y.get('usage'),t0=t0,t1=time.time(),errs=errs)
        except (OSError,http.client.HTTPException) as e:
            T.c=None;errs+=1
            if errs>4:raise
            time.sleep(2**errs)
def collect(r,jobs,path,port):
    seen=set()
    if os.path.exists(path):seen={json.loads(l)['id'] for l in open(path)}
    todo=[j for j in jobs if j['id'] not in seen];t=time.time();n=0;print(time.strftime('%H:%M:%S'),r,path,'todo',len(todo),flush=True);it=iter(todo)
    with open(path,'a') as f,ThreadPoolExecutor(4) as ex:
        P={ex.submit(send,port,r,j) for _,j in zip(range(8),it)}
        while P:
            D,P=wait(P,return_when=FIRST_COMPLETED)
            for d in D:
                f.write(C.enc(d.result())+'\n');n+=1
                j=next(it,None)
                if j:P.add(ex.submit(send,port,r,j))
            if n%200<len(D):f.flush();print(time.strftime('%H:%M:%S'),r,n,'/',len(todo),round(n/(time.time()-t),2),'per s',flush=True)
def lane(gpu,readers):
    for r in readers:
        port=18100+gpu;cmd=[S+'/llama/build/bin/llama-server','-m',f'{S}/models/{r}.gguf','--alias',r,'--host','127.0.0.1','--port',str(port),'-ngl','99','--kv-unified-per-slot','3072' if r in('phi4','qwen3-14b') else '8192','-np','4','--jinja','--no-webui','--device','CUDA0','--log-verbosity','4','--reasoning','off']
        with open(f'logs/{r}-{int(time.time())}.log','w') as lg:
            p=sp.Popen(cmd,env={**os.environ,'CUDA_VISIBLE_DEVICES':str(gpu)},stdout=lg,stderr=sp.STDOUT)
            try:
                for _ in range(400):
                    if p.poll() is not None:raise RuntimeError('server died '+r)
                    try:
                        if json.loads(urllib.request.urlopen(f'http://127.0.0.1:{port}/health',timeout=3).read()).get('status')=='ok':break
                    except OSError:pass
                    time.sleep(1)
                tx=open(lg.name,errors='replace').read();print(r,re.findall(r'offloaded\s+\d+/\d+ layers',tx)[-1:],flush=True)
                if r=='phi4':collect(r,[j for j in J if j['id'] in CH],f'{OUT}/{r}.jsonl',port)
                else:
                    collect(r,DJ,f'{OUT}/dev-{r}.jsonl',port)
                    if '--dev' not in sys.argv:collect(r,J,f'{OUT}/{r}.jsonl',port)
            finally:p.terminate();p.wait()
if __name__=='__main__':
    want=open('FREEZE.sha256').read().split()
    import hashlib
    for h,f in zip(want[::2],want[1::2]):assert hashlib.sha256(open(f,'rb').read()).hexdigest()==h,f
    a=[('qwen3-14b','ministral3-3b-instruct'),('phi4','qwen3-4b','qwen3-8b')]
    with ThreadPoolExecutor(2) as ex:
        for q in [ex.submit(lane,g,x) for g,x in enumerate(a)]:q.result()
    print('ALL_DONE',flush=True)
