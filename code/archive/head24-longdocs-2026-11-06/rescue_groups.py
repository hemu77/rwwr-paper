import json,os,shutil,socket,subprocess,sys,time,urllib.request
from pathlib import Path
from head_mask import Mask
from weights import digest
from head_cases import classify,pack
def run(root,dst):
    rd=lambda n:json.loads((dst/n).read_bytes())
    fx=rd('fixtures.json');ds=fx['dis'];vs=fx['val'];k=len(ds)
    base=rd('stock.json')['short'];full=rd('alloff.json')['short'];total=lambda a:sum(r['outcome']=='exact' and q['cat']=='pair' for r,q in zip(a,vs))
    cd=rd('regraded.json')['confirmation']
    if total(base[k:])-total(full[k:])<2 or max(cd[n]['joined'] for n in ('dela','delb'))>=2:
        return 'not triggered by primary controls'
    mask=Mask(root/'stock.gguf')
    with socket.socket() as so:so.bind(('127.0.0.1',0));port=so.getsockname()[1]
    host=f'127.0.0.1:{port}';env={**os.environ,'OLLAMA_HOST':host,'OLLAMA_MODELS':str(root/'rescue-models'),'OLLAMA_NUM_PARALLEL':'1','OLLAMA_MAX_LOADED_MODELS':'1','OLLAMA_NO_CLOUD':'1'}
    def req(ep,data=None):
        q=urllib.request.Request('http://'+host+'/api/'+ep,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(q,timeout=80) as f:return json.load(f)
    oll=shutil.which('ollama');log=(root/'rescue-server.log').open('xb');svc=subprocess.Popen([oll,'serve'],env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    def arm(tag,keep,rows,bl,ff):
        indices=[i for i in range(32) if i not in keep];path=root/(tag+'.gguf');info=mask.create(path,indices)
        m='edith-rescue-'+tag;mf=root/(tag+'.Modelfile');mf.write_text('FROM '+str(path)+'\n');subprocess.run([oll,'create',m,'-f',str(mf)],env=env,check=True,stdout=log,stderr=subprocess.STDOUT,timeout=110)
        def call(q):
            z=req('generate',dict(model=m,prompt=pack(q),raw=True,stream=False,keep_alive='2m',options=dict(num_ctx=1024,num_predict=24,seed=1701,temperature=0,num_gpu=99)));return z['response'],z['done_reason']
        call('Return OK.');assert req('ps')['models'][0]['size_vram']>1_000_000_000
        out=[];rescue=loss=exact=0
        for q,b,f in zip(rows,bl,ff):
            text,stop=call(q['q']);v=classify(q,text,stop);rescue+=q['cat']=='pair' and f['outcome']!='exact' and v=='exact';loss+=q['cat']=='control' and b['outcome']=='exact' and v!='exact';exact+=q['cat']=='pair' and v=='exact'
            out.append(dict(id=q['id'],text=text,finish=stop,outcome=v))
        blob=json.dumps(dict(kept=keep,artifact=info,short=out,rescue=rescue,control_loss=loss,pair_exact=exact),indent=2).encode()
        with (dst/(tag+'.json')).open('xb') as f:f.write(blob)
        assert (dst/(tag+'.json')).read_bytes()==blob
        req('generate',dict(model=m,keep_alive=0,stream=False));subprocess.run([oll,'rm',m],env=env,check=True,stdout=log,stderr=subprocess.STDOUT)
        assert path.parent==root and not path.is_symlink() and path.name==tag+'.gguf' and digest(path)==info['sha256'];path.unlink()
        print(tag,'done',flush=True);return (rescue,-loss)
    try:
        for _ in range(40):
            try:req('version');break
            except OSError:time.sleep(.4)
        else:raise RuntimeError('owned server failed')
        scores={i:arm(f'rescueg{i}',list(range(4*i,4*i+4)),ds,base[:k],full[:k]) for i in range(8)}
        g=max(scores,key=lambda i:(*scores[i],-i));chosen=list(range(g*4,g*4+4))
        arm('rescuevalidated',chosen,vs,base[k:],full[k:])
        for i in chosen:arm(f'rescueone{i}',[i],vs,base[k:],full[k:])
    finally:
        svc.terminate()
        try:svc.wait(10)
        except subprocess.TimeoutExpired:svc.kill();svc.wait(5)
        log.close()
    assert not subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()
    return 'complete: group '+str(g)
if __name__=='__main__':
    r,d=map(Path,sys.argv[1:]);v=run(r,d);b=json.dumps(dict(status=v)).encode()
    with (d/'rescue-status.json').open('xb') as f:f.write(b)
    assert (d/'rescue-status.json').read_bytes()==b
