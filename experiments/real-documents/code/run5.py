"""Two stages per reader; append-only and resumable by request id. python run5.py GPU reader..."""
import json,os,sys,time,hashlib,subprocess as sp,urllib.request
w=open('FREEZE5.sha256').read().split()
for h,f in zip(w[::2],w[1::2]):assert hashlib.sha256(open(f,'rb').read()).hexdigest()==h,f
import core as C,core5 as F
class J(dict):pass
import types;src=open('run.py').read();ns={'__name__':'runlib'};exec(src[:src.index('items=json')]+src[src.index('def body'):src.index('def lane')],ns);collect,S=ns['collect'],ns['S']
D=json.load(open('docs.json'));os.makedirs('raw5',exist_ok=True)
def jobs(ps):
    d={C.sha(p)[:24]:p for p in ps};return [dict(id=i,**d[i]) for i in sorted(d)]
def replies(path):return {x['id']:x for x in map(json.loads,open(path,encoding='utf8'))}
def go(gpu,readers):
    for r in readers:
        port=18200+gpu;cmd=[S+'/llama/build/bin/llama-server','-m',f'{S}/models/{r}.gguf','--alias',r,'--host','127.0.0.1','--port',str(port),'-ngl','99','-c','16384' if r in('phi4','qwen3-14b') else '32768','-np','4','--jinja','--no-webui','--device','CUDA0','--reasoning','off','--cache-ram','0']
        with open(f'logs/{r}-{int(time.time())}.log','w') as lg:
            p=sp.Popen(cmd,env={**os.environ,'CUDA_VISIBLE_DEVICES':str(gpu)},stdout=lg,stderr=sp.STDOUT)
            try:
                for _ in range(400):
                    if p.poll() is not None:raise RuntimeError('server died '+r)
                    try:
                        if json.loads(urllib.request.urlopen(f'http://127.0.0.1:{port}/health',timeout=3).read()).get('status')=='ok':break
                    except OSError:pass
                    time.sleep(1)
                P=f'raw5/{r}.jsonl';one=[]
                for d in D:
                    for q in d['questions']:
                        if r=='phi4':
                            one+=[F.stated(d,q,'current'),F.stated(d,q,'archived')]
                            if 'gold' in q:one.append(F.verify(d,q,q['gold']))
                        else:one+=[F.answer(d,q,'both'),F.answer(d,q,'hidden'),F.pick(d,q)]
                collect(r,jobs(one),P,port)
                if r!='phi4':
                    X=replies(P);get=lambda p:F.parse(X[C.sha(p)[:24]]['raw'],X[C.sha(p)[:24]]['stop']);two=[]
                    for d in D:
                        cur='\n'.join(d['current'])
                        for q in d['questions']:
                            for arm in('both','hidden'):
                                a=get(F.answer(d,q,arm))
                                if a and not F.unknown(a) and F.printed(a,cur):two.append(F.verify(d,q,a))
                            i=get(F.pick(d,q))
                            if i and i!='NONE':two.append(F.readline(d,q,int(i)-1))
                    collect(r,jobs(two),P,port)
            finally:p.terminate();p.wait()
if __name__=='__main__':
    os.makedirs('logs',exist_ok=True);go(int(sys.argv[1]),sys.argv[2:]);print('DONE5',sys.argv[1],flush=True)
