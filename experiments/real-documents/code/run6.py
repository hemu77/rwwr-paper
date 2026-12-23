"""Value check on the saved grammar replies of the confirmation pairs. python run6.py GPU reader... ; python run6.py export reader..."""
import json,os,sys,time,hashlib,glob,subprocess as sp,urllib.request
w=open('FREEZE6.sha256').read().split()
for h,f in zip(w[::2],w[1::2]):assert hashlib.sha256(open(f,'rb').read()).hexdigest()==h,f
import core as C,core2 as D,core4 as K,core5 as F,score as S0
src=open('run.py').read();ns={'__name__':'runlib'};exec(src[:src.index('items=json')]+src[src.index('def body'):src.index('def lane')],ns);collect,S=ns['collect'],ns['S']
I=json.load(open('items2.json'));L=K.jobs(I)[1];OLD=glob.glob('Jupyter*/raw4')[0];os.makedirs('raw6',exist_ok=True)
load=lambda p:{x['id']:x for x in map(json.loads,open(p,encoding='utf8'))}
def asks(r):
    X=load(f'{OLD}/{r}.jsonl');T={i['id']:i for i in I};o=[]
    for i,c,v,k,j in L:
        it=T[i];p,_,_,cur,gone=D.records(it,v);a=S0.parse(X[j]['raw'],X[j]['stop'],False);t=next(x['text'] for x in p if x['status']=='current')
        q=None
        if a is not None and a!='UNKNOWN' and any(f!=gone and it['values'][cur][f]==a for f in(0,1)):q=F.msg(F.VERIFY,{'question':it['free'][k],'proposed value':a,'passage':t},C.YESNO)
        o.append((i,c,q))
    return o
def go(gpu,readers):
    for r in readers:
        port=18300+gpu;cmd=[S+'/llama/build/bin/llama-server','-m',f'{S}/models/{r}.gguf','--alias',r,'--host','127.0.0.1','--port',str(port),'-ngl','99','-c','16384' if r=='qwen3-14b' else '32768','-np','4','--jinja','--no-webui','--device','CUDA0','--reasoning','off','--cache-ram','0']
        with open(f'logs/six-{r}-{int(time.time())}.log','w') as lg:
            p=sp.Popen(cmd,env={**os.environ,'CUDA_VISIBLE_DEVICES':str(gpu)},stdout=lg,stderr=sp.STDOUT)
            try:
                for _ in range(400):
                    if p.poll() is not None:raise RuntimeError('server died '+r)
                    try:
                        if json.loads(urllib.request.urlopen(f'http://127.0.0.1:{port}/health',timeout=3).read()).get('status')=='ok':break
                    except OSError:pass
                    time.sleep(1)
                d={C.sha(q)[:24]:q for _,_,q in asks(r) if q};collect(r,[dict(id=i,**d[i]) for i in sorted(d)],f'raw6/{r}.jsonl',port)
            finally:p.terminate();p.wait()
if sys.argv[1]=='export':
    for r in sys.argv[2:]:
        X=load(f'raw6/{r}.jsonl');o={}
        for i,c,q in asks(r):
            y='-'
            if q:
                x=X[C.sha(q)[:24]];y={'YES':'Y','NO':'N'}.get(F.parse(x['raw'],x['stop']),'M')
            o.setdefault(c,{}).setdefault(i,[]).append(y)
        for c in K.COND:print(r,c,' '.join(''.join(o[c][i['id']]) for i in I))
else:go(int(sys.argv[1]),sys.argv[2:]);print('DONE6',flush=True)
