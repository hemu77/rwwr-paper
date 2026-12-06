"""Matched branch intervention on scratch copies of the exact GGUF. No source edits."""
import ctypes, hashlib, json, os, shutil, socket, subprocess, sys, time, urllib.request
from pathlib import Path
from weights import digest,read_directory,read_f32
from sweep_cut import SHA
from depth_cases import panel

def silence(src,dst,layer,branch):
    assert type(layer)==int and 0<=layer<36 and branch in ("attn","ffn","both")
    assert dst.name==f"branch-{layer}-{branch}.gguf" and not dst.exists() and src.resolve()!=dst.resolve() and digest(src)==SHA
    d=read_directory(src); tt=d['tensors']; suffixes={k.split('.',2)[2] for k in tt if k.startswith(f'blk.{layer}.')}
    assert len(suffixes)==11 and not any('bias' in k for k in suffixes)
    assert {'attn_q.weight','attn_k.weight','attn_v.weight','attn_output.weight','ffn_up.weight','ffn_down.weight','ffn_gate.weight'}<=suffixes
    ranges=[]
    for key in (("attn","ffn") if branch=="both" else (branch,)):
        n=f"blk.{layer}.{key}_norm.weight";t=tt[n];a=read_f32(src,d,n)
        assert t['type']==0 and t['shape']==[2560] and len(a)==2560 and (a!=0).any()
        ranges.append((t['absolute_offset'],t['bytes'],n))
    ranges.sort();size=src.stat().st_size
    def segment(f,n,other=None,write=None):
        while n:
            v=f.read(min(4<<20,n)); assert v;n-=len(v)
            if write is not None:write.write(v)
            if other is not None:assert other.read(len(v))==v
    with src.open('rb') as f,dst.open('xb') as o:
        pos=0
        for start,n,_ in ranges:
            segment(f,start-pos,write=o);assert len(f.read(n))==n;o.write(bytes(n));pos=start+n
        segment(f,size-pos,write=o)
    with src.open('rb') as f,dst.open('rb') as o:
        pos=0
        for start,n,_ in ranges:
            segment(f,start-pos,other=o);f.seek(n,1);assert o.read(n)==bytes(n);pos=start+n
        segment(f,size-pos,other=o);assert not f.read(1) and not o.read(1)
    return dict(sha256=digest(dst),ranges=ranges,bytes=size,unchanged_outside=True)

def run(root,dest):
    src=root/'stock.gguf';assert digest(src)==SHA
    load=lambda n:json.loads((dest/n).read_bytes())
    sel=load('selection.json');chosen=[24,sel['worst']];assert len(set(chosen))==2
    queries=load('worlds.json')['confirmation'];assert queries==panel(351881,4)
    with socket.socket() as so:so.bind(('127.0.0.1',0));port=so.getsockname()[1]
    host=f'127.0.0.1:{port}';env={**os.environ,'OLLAMA_HOST':host,'OLLAMA_MODELS':str(root/'branch-models'),'OLLAMA_NUM_PARALLEL':'1','OLLAMA_MAX_LOADED_MODELS':'1','OLLAMA_NO_CLOUD':'1'}
    def req(ep,data=None):
        r=urllib.request.Request('http://'+host+'/api/'+ep,data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(r,timeout=100) as f:return json.load(f)
    log=(root/'branches-server.log').open('xb');oll=shutil.which('ollama');svc=subprocess.Popen([oll,'serve'],env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    options=load('stock.json')['options'];arms=[(None,'stock')]+[(i,b) for i in chosen for b in ('attn','ffn','both')]
    def simple(q):return "<|im_start|>system\nUse only the supplied evidence. Return just the requested value or label. No commentary.<|im_end|>\n<|im_start|>user\n"+q+"<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
    try:
        for _ in range(50):
            try:req('version');break
            except OSError:time.sleep(.3)
        else:raise RuntimeError("no owned server")
        for i,b in arms:
            tag='branch-stock' if i is None else f'branch-{i}-{b}';model='edith-'+tag;path=src if i is None else root/(tag+'.gguf')
            info={'sha256':SHA} if i is None else silence(src,path,i,b)
            mf=root/(tag+'.Modelfile');mf.write_text('FROM '+str(path)+'\n')
            subprocess.run([oll,'create',model,'-f',str(mf)],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=180)
            def call(q):
                p=simple(q);r=req('generate',dict(model=model,prompt=p,raw=True,options=options,stream=False,keep_alive='3m'))
                return dict(raw=r['response'],finish=r['done_reason'],input_sha=hashlib.sha256(p.encode()).hexdigest())
            call('Reply OK.');ps=req('ps')['models'];assert len(ps)==1 and ps[0]['size_vram']>1_000_000_000 and ps[0]['name'].split(':')[0]==model
            rr=[dict(id=q['id'],**call(q['q'])) for q in queries]
            data=dict(layer=i,branch=b,artifact=info,vram=ps[0]['size_vram'],depth=rr)
            blob=json.dumps(data,indent=2).encode()
            for dr in (root,dest):
                with (dr/(tag+'.json')).open('xb') as f:f.write(blob)
                assert (dr/(tag+'.json')).read_bytes()==blob
            req('generate',dict(model=model,keep_alive=0,stream=False));subprocess.run([oll,'rm',model],env=env,check=True,stdout=log,stderr=subprocess.STDOUT)
            if i is not None:
                assert path.parent.resolve()==root.resolve() and not path.is_symlink() and path.name==f'branch-{i}-{b}.gguf' and digest(path)==info['sha256']
                path.unlink()
            print(tag,'saved',len(rr),flush=True)
    finally:
        svc.terminate()
        try:svc.wait(12)
        except subprocess.TimeoutExpired:svc.kill();svc.wait(5)
        log.close()
    idle=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()
    assert not idle and digest(src)==SHA
    fs=['branch-stock.json']+[f'branch-{i}-{b}.json' for i,b in arms if i is not None]
    blob=json.dumps(dict(files={n:digest(dest/n) for n in fs},gpu_after=idle,source_after=SHA),indent=2).encode()
    with (dest/'branches-complete.json').open('xb') as f:f.write(blob)
    assert (dest/'branches-complete.json').read_bytes()==blob
if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
