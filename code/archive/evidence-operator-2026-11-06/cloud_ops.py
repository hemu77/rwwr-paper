"""Isolated GPU evaluation shared by all registered arms. No production service or user data."""
import collections, hashlib, json, os, random, re, shutil, socket, statistics, subprocess, sys, time, urllib.request
from pathlib import Path
from evidence_ops import test, prompt, value_from_ids, deterministic
from depth_cases import panel
from sweep_cut import cut, digest, SHA

def main(root, dest):
    src=root/"stock.gguf";assert digest(src)==SHA and shutil.disk_usage(root).free>14_000_000_000
    def save(name,data):
        b=json.dumps(data,indent=2).encode()
        for dr in (root,dest):
            with (dr/name).open("xb") as f:f.write(b)
            assert (dr/name).read_bytes()==b
    # Each arm gets a disposable GGUF and one local content-addressed import. Remove only this arm's
    # SHA-verified scratch file and registered Ollama name after unloading; preserve all raw scientific results.
    with socket.socket() as so:so.bind(("127.0.0.1",0));port=so.getsockname()[1]
    host=f"127.0.0.1:{port}"; env={**os.environ,"OLLAMA_HOST":host,"OLLAMA_MODELS":str(root/"models"),"OLLAMA_MAX_LOADED_MODELS":"1","OLLAMA_NUM_PARALLEL":"1","OLLAMA_NO_CLOUD":"1"}
    def req(ep,data=None):
        r=urllib.request.Request("http://"+host+"/api/"+ep,data=None if data is None else json.dumps(data).encode(),headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(r,timeout=100) as f:return json.load(f)
    log=(root/"server.log").open("xb");oll=shutil.which("ollama");assert oll
    svc=subprocess.Popen([oll,"serve"],env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    opts=dict(temperature=0,seed=1701,num_predict=24,num_ctx=3072,num_gpu=99)
    def call(model,p):
        t=time.perf_counter();v=req("generate",dict(model=model,prompt=p,raw=True,options=opts,stream=False,keep_alive="3m"))
        assert 0<v["prompt_eval_count"]<3000 and v.get("done")
        return dict(raw=v["response"],finish=v["done_reason"],n=v["eval_count"],pn=v["prompt_eval_count"],ms=(time.perf_counter()-t)*1000,input_sha=hashlib.sha256(p.encode()).hexdigest())
    def simple(q):
        return "<|im_start|>system\nUse only the supplied evidence. Return just the requested value or label. No commentary.<|im_end|>\n<|im_start|>user\n"+q+"<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
    public,gold=test()
    dis=panel(271941,2); confirm=panel(351881,4)
    assert not ({r['q'] for r in dis}&{r['q'] for r in confirm})
    save("worlds.json",dict(public=public,gold=gold,discovery=dis,confirmation=confirm))
    def arm(tag,layer,extended=False,confirmation=False):
        m="edith-proof-"+tag; path=src if layer is None else root/(tag+".gguf")
        info={"sha256":SHA,"bytes":src.stat().st_size} if layer is None else cut(src,path,layer)
        if layer==31:assert info["sha256"]=="790639f91290263f674432bc3037c59e7c022352de0f0ec8f162773689f938b0"
        if layer==24:assert info["sha256"]=="ea85287eecbe39538182f9b72c7775856ad9ae6ef09c5db403b88f1fd4a0b9b7"
        mf=root/(tag+".Modelfile");mf.write_text("FROM "+str(path)+"\n")
        subprocess.run([oll,"create",m,"-f",str(mf)],env=env,check=True,timeout=180,stdout=log,stderr=subprocess.STDOUT)
        call(m,simple("Reply OK."));ps=req("ps")["models"]
        assert len(ps)==1 and ps[0]["name"].split(":")[0]==m and ps[0]["size_vram"]>1_000_000_000
        tele=subprocess.check_output(["nvidia-smi","--query-gpu=name,memory.used,temperature.gpu","--format=csv,noheader"],text=True).strip()
        assert "A16" in tele
        evidence=[];depth=[]
        if extended:
            ids=list(public);random.Random(482).shuffle(ids)
            if layer is not None:ids.reverse()
            for j,k in enumerate(ids):
                c=public[k]
                for style in (("direct","pointer") if j%2==0 else ("pointer","direct")):
                    v=call(m,prompt(c,style));raw=v["raw"].strip()
                    pred=(raw if re.fullmatch(r"-?\d+|UNKNOWN",raw) else "INVALID") if style=="direct" else value_from_ids(c,raw)
                    evidence.append(dict(id=k,style=style,pred=pred if v["finish"]=="stop" else "INVALID",**v))
        for row in (confirm if confirmation else dis):
            v=call(m,simple(row["q"]));depth.append(dict(id=row["id"],**v))
        record=dict(layer=layer,artifact=info,vram=ps[0]["size_vram"],board=tele,options=opts,depth=depth,evidence=evidence)
        save(tag+".json",record)
        req("generate",dict(model=m,keep_alive=0,stream=False))
        subprocess.run([oll,"rm",m],env=env,check=True,stdout=log,stderr=subprocess.STDOUT,timeout=60)
        if layer is not None:
            assert path.parent.resolve()==root.resolve() and not path.is_symlink() and path.name==tag+".gguf" and digest(path)==info["sha256"]
            path.unlink()
        print(tag,"saved",len(evidence),len(depth),flush=True)
        return record
    try:
        for _ in range(50):
            try: ver=req("version");break
            except OSError:time.sleep(.3)
        else:raise RuntimeError("server failed")
        stock=arm("stock",None,True)
        def metrics(res,refs):
            base={r['id']:r for r in stock['depth']}; ans={r['id']:r for r in refs};z=[]
            for r in res["depth"]:
                t=ans[r['id']]['answer'];ok=r['raw'].strip()==t and r['finish']=='stop';a=base[r['id']]
                bok=a['raw'].strip()==t and a['finish']=='stop';z.append((ok,not ok and r['raw'].strip() in ('PERMIT','DONE') and t in ('DENY','UNVERIFIED'),bok and not ok))
            return tuple(sum(v[i] for v in z) for i in range(3))
        order=list(range(36));random.Random(61039).shuffle(order);order.remove(31);order.insert(0,31)
        scores={}; files=["worlds.json","stock.json"]
        for layer in order:
            tag=f"drop{layer:02}"; rr=arm(tag,layer,layer==31);scores[layer]=metrics(rr,dis);files.append(tag+".json")
        ranked=sorted((i for i in scores if i not in (24,31)),key=lambda i:(-scores[i][0],scores[i][1],scores[i][2],i))
        worst=sorted(ranked,key=lambda i:(scores[i][0],-scores[i][1],-scores[i][2],i))[0]
        winners=list(dict.fromkeys([None,31,24,ranked[0],worst]))
        save("selection.json",dict(discovery=scores,best=ranked[0],worst=worst,confirmation=winners));files.append("selection.json")
        for layer in winners:
            tag="checkstock" if layer is None else f"check{layer:02}";arm(tag,layer,confirmation=True);files.append(tag+".json")
        assert digest(src)==SHA
    finally:
        svc.terminate()
        try:svc.wait(12)
        except subprocess.TimeoutExpired:svc.kill();svc.wait(5)
        log.close()
    idle=subprocess.check_output(["nvidia-smi","--query-compute-apps=pid","--format=csv,noheader"],text=True).strip()
    save("complete.json",dict(files={n:digest(dest/n) for n in files},gpu_after=idle,version=ver,source_after=SHA))
    assert not idle
if __name__=="__main__":main(Path(sys.argv[1]),Path(sys.argv[2]))
