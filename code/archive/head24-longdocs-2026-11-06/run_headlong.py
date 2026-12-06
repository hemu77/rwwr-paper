import hashlib,json,os,random,re,shutil,socket,subprocess,sys,time,urllib.request
from pathlib import Path
from weights import digest
from sweep_cut import cut,SHA
from head_mask import Mask
import head_cases as hc, long_cases as lc

def run(root,dest,prev):
    def save(n,d):
        raw=json.dumps(d,ensure_ascii=True,indent=2).encode()
        for dr in (root,dest):
            with (dr/n).open('xb') as f:f.write(raw)
            assert (dr/n).read_bytes()==raw
    src=root/'stock.gguf';mask=Mask(src);stockhash=digest(src)
    dis,val=hc.cases(json.loads((prev/'worlds.json').read_bytes())['confirmation'])
    ld=lc.make(root)
    from tokenizers import Tokenizer
    tok=Tokenizer.from_file(str(root/'tokenizer.json')); num=lambda s:len(tok.encode(s,add_special_tokens=False).ids)
    for r in ld:
        r['nt']=num(lc.prompt(r));assert 2000<=r['nt']<16384-r['cap']-16,(r['id'],r['nt'])
    docs={r['doc']:r['text'] for r in ld}
    save('fixtures.json',dict(dis=dis,val=val,docs=docs,long=[{k:v for k,v in r.items() if k!='text'} for r in ld],
        text_sha={k:hashlib.sha256(v.encode()).hexdigest() for k,v in docs.items()},tokenizer_sha=digest(root/'tokenizer.json'),stock=stockhash))
    with socket.socket() as so:so.bind(('127.0.0.1',0));port=so.getsockname()[1]
    host=f'127.0.0.1:{port}';env={**os.environ,'OLLAMA_HOST':host,'OLLAMA_MODELS':str(root/'models'),'OLLAMA_MAX_LOADED_MODELS':'1','OLLAMA_NUM_PARALLEL':'1','OLLAMA_NO_CLOUD':'1'}
    def req(ep,d=None):
        q=urllib.request.Request('http://'+host+'/api/'+ep,data=None if d is None else json.dumps(d).encode(),headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(q,timeout=100) as f:return json.load(f)
    oll=shutil.which('ollama');log=(root/'server.log').open('xb');svc=subprocess.Popen([oll,'serve'],env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    def call(m,p,ctx,cap):
        t=time.perf_counter();v=req('generate',dict(model=m,prompt=p,raw=True,stream=False,keep_alive='2m',options=dict(num_ctx=ctx,num_predict=cap,temperature=0,seed=1701,num_gpu=99)))
        assert v['done'];return dict(text=v['response'],finish=v['done_reason'],n=v['eval_count'],pn=v.get('prompt_eval_count',0),ms=round((time.perf_counter()-t)*1000,3),
            eval_ns=v.get('eval_duration'),prefill_ns=v.get('prompt_eval_duration'),input_sha=hashlib.sha256(p.encode()).hexdigest())
    def arm(tag,kind,ids,short=(),long=()):
        m='edith-hl-'+tag;path=src if kind=='stock' else root/(tag+'.gguf')
        if kind=='stock':info={'sha256':SHA}
        elif kind=='cut':
            info=cut(src,path,31);assert info['sha256']=='790639f91290263f674432bc3037c59e7c022352de0f0ec8f162773689f938b0'
        else:info=mask.create(path,ids)
        mf=root/(tag+'.Modelfile');mf.write_text('FROM '+str(path)+'\n')
        subprocess.run([oll,'create',m,'-f',str(mf)],env=env,check=True,stdout=log,stderr=subprocess.STDOUT,timeout=110)
        ctx=16384 if long else 1024;call(m,hc.pack('Return OK.'),ctx,8)
        ps=req('ps')['models'];assert len(ps)==1 and ps[0]['name'].split(':')[0]==m and ps[0]['size_vram']>1_000_000_000
        board=subprocess.check_output(['nvidia-smi','--query-gpu=name,memory.used,temperature.gpu','--format=csv,noheader'],text=True).strip();assert 'A16' in board
        rr=[];ll=[]
        for r in short:
            v=call(m,hc.pack(r['q']),1024,24);rr.append(dict(id=r['id'],outcome=hc.classify(r,v['text'],v['finish']),**v))
        for r in long:
            v=call(m,lc.prompt(r),16384,r['cap']);assert v['pn']>0
            ll.append(dict(id=r['id'],slots=lc.grade(r,v['text'],v['finish']),independent_tokens=r['nt'],**v))
        d=dict(tag=tag,kind=kind,artifact=info,heads=ids,gpu=board,vram=ps[0]['size_vram'],short=rr,long=ll)
        save(tag+'.json',d)
        req('generate',dict(model=m,keep_alive=0,stream=False));subprocess.run([oll,'rm',m],env=env,check=True,stdout=log,stderr=subprocess.STDOUT,timeout=60)
        if kind!='stock':
            assert path.parent.resolve()==root.resolve() and path.name==tag+'.gguf' and not path.is_symlink() and digest(path)==info['sha256']
            path.unlink()
        print(tag,'saved',len(rr),len(ll),flush=True)
        return d
    files=['fixtures.json']
    def add(*a,**kw):
        v=arm(*a,**kw);files.append(v['tag']+'.json');return v
    try:
        for _ in range(60):
            try:version=req('version');break
            except OSError:time.sleep(.25)
        else:raise RuntimeError('private GPU server unavailable')
        keys=list(docs);half0={name for i,name in enumerate(keys) if (i//2+i%2)%2==0}
        L0=[r for r in ld if r['doc'] in half0];L1=[r for r in ld if r['doc'] not in half0]
        add('longstocka','stock',[],long=L0);add('longcut31','cut',[],long=L1+L0);add('longstockb','stock',[],long=L1)
        base=add('stock','stock',[],dis+val); sham=add('sham','mask',[],dis); full=add('alloff','mask',list(range(32)),dis+val)
        st={r['id']:r for r in base['short'][:len(dis)]}
        assert all((r['text'],r['finish'])==(st[r['id']]['text'],st[r['id']]['finish']) for r in sham['short'])
        assert not any(x['id'].startswith('old-') and x['outcome']!='exact' for x in base['short'][:len(dis)])
        assert any(x['id'].startswith('old-') and x['outcome']=='joined' for x in full['short'][:len(dis)]),'Positive control failed: do not localize'
        def stats(d):
            rows={v['id']:v for v in d['short']};p=[r for r in dis if r['cat']=='pair' and st[r['id']]['outcome']=='exact'];c=[r for r in dis if r['cat']=='control' and st[r['id']]['outcome']=='exact']
            return [sum(rows[r['id']]['outcome']=='joined' for r in p),sum(rows[r['id']]['outcome']!='exact' for r in p),sum(rows[r['id']]['outcome']!='exact' for r in c)]
        ids=list(range(32));random.Random(804412).shuffle(ids);scores={}
        for h in ids:scores[h]=stats(add(f'h{h:02}','mask',[h],dis))
        groups={}
        for g in range(8):groups[g]=stats(add(f'g{g}','mask',list(range(4*g,4*g+4)),dis))
        rank=lambda d:sorted(d,key=lambda h:(-d[h][0],-d[h][1],d[h][2],h))
        a,b=rank(scores)[:2];grp=rank(groups)[0];save('selection.json',dict(scores=scores,groups=groups,a=a,b=b,group=grp));files.append('selection.json')
        keeps=lambda kept:[k for k in range(32) if k not in kept]
        for tag,hs in [('dela',[a]),('delb',[b]),('deltwo',[a,b]),('onlya',keeps([a])),('onlyb',keeps([b])),('onlytwo',keeps([a,b])),('delgroup',list(range(4*grp,4*grp+4)))]:
            add(tag,'mask',hs,val)
        add('restored','stock',[],val)
        assert digest(src)==SHA
    finally:
        svc.terminate()
        try:svc.wait(10)
        except subprocess.TimeoutExpired:svc.kill();svc.wait(5)
        log.close()
    idle=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()
    logtext=(root/'server.log').read_text(errors='replace')
    trunc=[l[-300:] for l in logtext.splitlines() if 'truncating input prompt' in l.lower()]
    assert not idle and not trunc,(idle,trunc)
    save('COMPLETE.json',dict(files={n:digest(dest/n) for n in files},gpu_after=idle,stock_after=SHA,version=version,truncation_warnings=trunc))
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
