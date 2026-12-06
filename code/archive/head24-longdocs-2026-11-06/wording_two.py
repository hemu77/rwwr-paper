"""Post-hoc transfer: hold numbers and target order fixed, vary only 'joined' vs 'separated'."""
import hashlib,json,os,random,shutil,socket,subprocess,sys,time,urllib.request
from pathlib import Path
from head_mask import Mask
from head_cases import pack,classify
from weights import digest
from sweep_cut import SHA
def cases():
    rng=random.Random(624079);rows=[]
    for j in range(8):
        a,b=map(str,rng.sample(range(105,998),2));pair=[b,a]
        for verb in ('joined','separated'):
            rows.append(dict(id=f'w{j}-{verb}',verb=verb,q=f'Bay record: {a} boxes. Hill record: {b} boxes. Return Hill then Bay as two integers {verb} by a colon, no spaces.',pair=pair,ans=':'.join(pair),sep=':',cat='pair'))
    assert all(rows[i]['q'].replace('joined by','separated by')==rows[i+1]['q'] for i in range(0,16,2))
    return rows
def run(r,d):
    src=r/'stock.gguf';masks=Mask(src);qs=cases()
    with socket.socket() as so:so.bind(('127.0.0.1',0));port=so.getsockname()[1]
    host=f'127.0.0.1:{port}';env={**os.environ,'OLLAMA_HOST':host,'OLLAMA_MODELS':str(r/'wordingmodels'),'OLLAMA_NUM_PARALLEL':'1','OLLAMA_MAX_LOADED_MODELS':'1','OLLAMA_NO_CLOUD':'1'}
    def req(ep,data=None):
        q=urllib.request.Request('http://'+host+'/api/'+ep,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(q,timeout=80) as f:return json.load(f)
    oll=shutil.which('ollama');log=(r/'wording-server.log').open('xb');svc=subprocess.Popen([oll,'serve'],env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    arms=[('stock',None),('drop02',[2]),('alloff',list(range(32))),('only02',[i for i in range(32) if i!=2]),('drop29',[29]),('drop30',[30])]
    arms=arms[:2]  # Time-reserve fallback: stock and drop02 only; never substitute for unrun arms.
    outcomes={}
    try:
        for _ in range(50):
            try:req('version');break
            except OSError:time.sleep(.3)
        else:raise RuntimeError('no owned server')
        for j,(name,ids) in enumerate(arms):
            path=src if ids is None else r/('wording-'+name+'.gguf');info={'sha256':SHA} if ids is None else masks.create(path,ids);model='edith-wording-'+name
            mf=r/('wording-'+name+'.Modelfile');mf.write_text('FROM '+str(path)+'\n');subprocess.run([oll,'create',model,'-f',str(mf)],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=110)
            def call(q):
                p=pack(q);z=req('generate',dict(model=model,raw=True,stream=False,prompt=p,keep_alive='2m',options=dict(num_ctx=1024,num_predict=24,seed=1701,temperature=0,num_gpu=99)))
                return z['response'],z['done_reason'],hashlib.sha256(p.encode()).hexdigest()
            call('Return OK.');assert req('ps')['models'][0]['size_vram']>1_000_000_000
            seq=qs[:];random.Random(5100+j).shuffle(seq);rr=[]
            for q in seq:
                t,f,h=call(q['q']);rr.append(dict(id=q['id'],raw=t,finish=f,sha=h,outcome=classify(q,t,f)))
            outcomes[name]=rr;b=json.dumps(dict(rows=rr,artifact=info),indent=2).encode();p=d/('wording-'+name+'.json')
            with p.open('xb') as f:f.write(b)
            assert p.read_bytes()==b
            req('generate',dict(model=model,keep_alive=0,stream=False));subprocess.run([oll,'rm',model],env=env,stdout=log,stderr=subprocess.STDOUT,check=True)
            if ids is not None:
                assert path.parent==r and path.name=='wording-'+name+'.gguf' and not path.is_symlink() and digest(path)==info['sha256'];path.unlink()
            print(name,'done',flush=True)
    finally:
        svc.terminate()
        try:svc.wait(10)
        except subprocess.TimeoutExpired:svc.kill();svc.wait(5)
        log.close()
    assert not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip() and digest(src)==SHA
    sm={k:{v:{o:sum(x['id'].endswith('-'+v) and x['outcome']==o for x in rr) for o in ('exact','joined','other','nonterminal','other_separator','reversed')} for v in ('joined','separated')} for k,rr in outcomes.items()}
    b=json.dumps(dict(scope='time-reserve two-arm check, eight new worlds; only stock and drop02',cases=qs,counts=sm,gpu_after=''),indent=2).encode()
    with (d/'wording-transfer.json').open('xb') as f:f.write(b)
    assert (d/'wording-transfer.json').read_bytes()==b
if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
