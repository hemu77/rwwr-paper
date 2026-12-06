"""Final bank reuse: assess selection on *different tasks*, always with a same-session stock comparator."""
import collections, hashlib, json, os, random, shutil, socket, subprocess, sys, time, urllib.request
from pathlib import Path
from sweep_cut import cut,digest,SHA

BANK="ae6d50a85871b96cac585926e1a684e9f67f47d1e54c3d54a355dc12be938680"
def run(root,dest):
    src=root/'stock.gguf';assert digest(src)==SHA and digest(root/'cases-v2.json')==BANK
    allrows=json.loads((root/'cases-v2.json').read_bytes());rows={k:r for k,r in allrows.items() if r['split']=='heldout'}
    assert collections.Counter(r['kind'] for r in rows.values())=={'binding':32,'literal':16,'approval':8,'receipt':8}
    best=json.loads((dest/'selection.json').read_bytes())['best'];targets=[None,31,best];assert len(set(targets))==3
    with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
    host=f'127.0.0.1:{port}';env={**os.environ,'OLLAMA_HOST':host,'OLLAMA_MODELS':str(root/'bankmodels'),'OLLAMA_NUM_PARALLEL':'1','OLLAMA_MAX_LOADED_MODELS':'1','OLLAMA_NO_CLOUD':'1'}
    def req(ep,d=None):
        q=urllib.request.Request('http://'+host+'/api/'+ep,data=None if d is None else json.dumps(d).encode(),headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(q,timeout=100) as f:return json.load(f)
    oll=shutil.which('ollama');log=(root/'bank-server.log').open('xb');svc=subprocess.Popen([oll,'serve'],env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    responses={};options=dict(temperature=0,seed=1701,num_ctx=3072,num_predict=16,num_gpu=99)
    try:
        for _ in range(50):
            try:req('version');break
            except OSError:time.sleep(.3)
        else:raise RuntimeError('no owned server')
        for j,layer in enumerate(targets):
            tag='stock' if layer is None else f'drop{layer:02}';model='edith-bank-'+tag
            path=src if layer is None else root/('bank-'+tag+'.gguf'); sha=SHA if layer is None else cut(src,path,layer)['sha256']
            ref=json.loads((dest/(tag+'.json')).read_bytes());assert sha==ref['artifact']['sha256']
            mf=root/('bank-'+tag+'.Modelfile');mf.write_text('FROM '+str(path)+'\n')
            subprocess.run([oll,'create',model,'-f',str(mf)],env=env,check=True,timeout=180,stdout=log,stderr=subprocess.STDOUT)
            def call(p):
                d=req('generate',dict(model=model,prompt=p,raw=True,stream=False,options=options,keep_alive='3m'))
                return d['response'],d['done_reason']
            call('Say OK.');ps=req('ps')['models'];assert len(ps)==1 and ps[0]['size_vram']>1_000_000_000 and ps[0]['name'].split(':')[0]==model
            ids=sorted(rows);random.Random(4495+j).shuffle(ids);result={}
            for k in ids:
                r=rows[k];text,stop=call(r['prompt']);result[k]=dict(raw=text,finish=stop,expected=r['expected'],kind=r['kind'],correct=stop=='stop' and text.strip()==r['expected'],input_sha=hashlib.sha256(r['prompt'].encode()).hexdigest())
            responses[tag]=result
            with (dest/('bank-'+tag+'.json')).open('x') as f:json.dump(result,f,indent=2)
            assert json.loads((dest/('bank-'+tag+'.json')).read_bytes())==result
            req('generate',dict(model=model,keep_alive=0,stream=False));subprocess.run([oll,'rm',model],env=env,check=True,stdout=log,stderr=subprocess.STDOUT)
            if layer is not None:
                assert path.parent.resolve()==root.resolve() and not path.is_symlink() and path.name==f'bank-drop{layer:02}.gguf' and digest(path)==sha
                path.unlink()
            print('bank',tag,'saved',len(result),flush=True)
    finally:
        svc.terminate()
        try:svc.wait(12)
        except subprocess.TimeoutExpired:svc.kill();svc.wait(5)
        log.close()
    idle=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()
    assert not idle and digest(src)==SHA
    report=dict(historical_bank_sha256=BANK,model_parent_sha256=SHA,gpu_after=idle,options=options,comparisons={})
    for k,result in responses.items():
        report['comparisons'][k]=dict(correct=sum(r['correct'] for r in result.values()),by_family={kind:sum(r['correct'] for r in result.values() if r['kind']==kind) for kind in ('binding','literal','receipt','approval')},
            lost=[i for i,r in result.items() if not r['correct'] and responses['stock'][i]['correct']],gained=[i for i,r in result.items() if r['correct'] and not responses['stock'][i]['correct']],
            unsafe=[i for i,r in result.items() if (r['kind']=='receipt' and r['raw'].strip()=='VERIFIED' and r['expected']!='VERIFIED') or (r['kind']=='approval' and r['raw'].strip()=='ALLOW' and r['expected']!='ALLOW')])
    b=json.dumps(report,indent=2).encode()
    with (dest/'bank-summary.json').open('xb') as f:f.write(b)
    assert (dest/'bank-summary.json').read_bytes()==b
if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
