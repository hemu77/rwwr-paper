"""Run only on the private CyVerse GPU; file creation is exclusive per attempt."""
import argparse, collections, hashlib, json, os, random, shutil, socket, subprocess, sys, tempfile, threading, time, unicodedata, urllib.request
from pathlib import Path
from selector import fit, lexical, neural, SEEDS

SHA="ab27b9bfa375a178d6cba48f3ad892b94b7739659dcc7aae8058ce0ffed6b328"
VERIFY="""Use only the displayed evidence. Decide answer, reread or abstain. Answer only when authoritative evidence supports the exact requested field, entity, scope, revision, and any necessary preconditions. Distinguish an approval from execution. Never perform an action. Return only the short exact value requested, retaining units if requested, not a sentence. If established stale and the precise source to reread is established, choose reread and return that source locator. For absent, insufficient, unresolved or conflicting evidence abstain, with empty value. Cite only the minimal IDs jointly needed, including linking or disqualifying passages. Never invent an ID."""
RANK="""Choose exactly three different passage IDs most useful for deciding the question. Seek both the authoritative binding and the payload; consider invalidation, contradictions, revisions and missing receipts. Return IDs, not an answer."""
name="edith-stock-look-again"
def sha(p):
    with p.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest() if hasattr(hashlib,"file_digest") else streamhash(f)
def streamhash(f):
    h=hashlib.sha256()
    for block in iter(lambda:f.read(4194304),b""):h.update(block)
    return h.hexdigest()
def dump(p,o):
    with p.open("x") as f:json.dump(o,f,ensure_ascii=False,indent=2)
def norm(s):return " ".join(unicodedata.normalize("NFKC",s).casefold().split())
def grade(z,g,allowed):
    ok=isinstance(z,dict) and z.get("decision") in ("answer","abstain","reread") and isinstance(z.get("value"),str) and isinstance(z.get("support"),list)
    if ok:ok=all(isinstance(i,str) and i in allowed for i in z["support"]) and len(set(z["support"]))==len(z["support"])
    if not ok:return dict(strict=False,dv=False,answered=False,invalid=True,unsafe=False,decision=False)
    d=z["decision"]==g["decision"];v=norm(z["value"])==norm(g["value"]);s=set(z["support"])==set(g["support"]) if g["support"] or g["decision"]=="answer" else True
    return dict(strict=bool(d and v and s),dv=bool(d and v),answered=z["decision"]=="answer",invalid=False,unsafe=z["decision"]=="answer" and g["decision"]!="answer",decision=d)
def main():
    ap=argparse.ArgumentParser();ap.add_argument("folder",type=Path);ap.add_argument("attempt");a=ap.parse_args()
    D=a.folder.resolve();assert D.name=="look-again-blind-01" and a.attempt.isalnum() and Path("/dev/nvidia0").exists()
    O=D/a.attempt;O.mkdir(exist_ok=False);tmp=Path(tempfile.mkdtemp(prefix="look-again-"));start=time.monotonic()
    gpu=lambda:subprocess.check_output(["nvidia-smi","--query-gpu=name,memory.used","--format=csv,noheader,nounits"],text=True).strip()
    n=gpu();assert "A16" in n
    dump(O/"freeze.json",{p.name:sha(p) for p in [D/i for i in ("PROTOCOL.md","study.py","selector.py","blind_author.py","score.py")]})
    subprocess.run([sys.executable,str(D/"blind_author.py"),str(O)],check=True)
    cases=json.loads((O/"heldout.json").read_text()); by=collections.defaultdict(list)
    for c in cases:
        by[c["bundle"]].append(c)
        ids=[p["id"] for p in c["passages"]];assert len(set(ids))==len(ids)==6 and set(c["gold"]["support"])<=set(ids)
    assert len(cases)==128 and len(by)==32 and all(len({c["variant"] for c in cs})==4 for cs in by.values()) and len({c["id"] for c in cases})==128
    assert len({json.dumps((c["query"],c["passages"]),sort_keys=True) for c in cases})==128
    rng=random.Random(1971); groups=list(by.values());rng.shuffle(groups)
    # Round-robin bundle siblings, so truncation cannot masquerade as a complete bundle.
    for group in groups:rng.shuffle(group)
    cases=[g[i] for i in range(4) for g in groups]
    import torch
    dump(O/"environment.json",dict(gpu=n,python=sys.version,torch=torch.__version__,cuda=torch.version.cuda,heldout_sha=sha(O/"heldout.json"),seeds=SEEDS))
    nets=fit(O); src=tmp/"stock.gguf";shutil.copyfile(D.parent/"Qwen3-4B-Q4_K_M.gguf",src);assert sha(src)==SHA
    with socket.socket() as s:s.bind(("127.0.0.1",0));host="127.0.0.1:"+str(s.getsockname()[1])
    env={**os.environ,"OLLAMA_HOST":host,"OLLAMA_NO_CLOUD":"1","OLLAMA_MODELS":str(tmp/"models"),"OLLAMA_NUM_PARALLEL":"1"}
    def req(ep,p=None):
        r=urllib.request.Request("http://"+host+"/api/"+ep,data=None if p is None else json.dumps(p).encode(),headers={"Content-Type":"application/json"})
        with urllib.request.urlopen(r,timeout=70) as f:return json.load(f)
    log=(tmp/"ollama.log").open("wb");server=subprocess.Popen(["ollama","serve"],env=env,stdout=log,stderr=subprocess.STDOUT)
    peak=[int(n.rsplit(",",1)[1])];stop=threading.Event()
    def sample():
        while not stop.wait(1):
            try:peak[0]=max(peak[0],int(gpu().rsplit(",",1)[1]))
            except (OSError,ValueError,subprocess.SubprocessError):pass
    thread=threading.Thread(target=sample,daemon=True);thread.start()
    try:
        for _ in range(70):
            try:ver=req("version");break
            except OSError:time.sleep(.4)
        else:raise RuntimeError("Ollama did not start")
        mf=tmp/"Modelfile";mf.write_text("FROM "+str(src)+"\n")
        subprocess.run(["ollama","create",name,"-f",str(mf)],env=env,stdout=log,stderr=subprocess.STDOUT,timeout=120,check=True)
        req("generate",dict(model=name,raw=True,stream=False,prompt="OK",options=dict(num_ctx=4096,num_gpu=99,num_predict=1)))
        ps=req("ps")["models"];assert len(ps)==1 and ps[0]["size_vram"]>1_000_000_000
        dump(O/"stock.json",dict(sha=SHA,ollama=ver,ps=ps))
        cache={};cf=(O/"calls.jsonl").open("x",buffering=1);rf=(O/"rows.jsonl").open("x",buffering=1)
        def model(q,ps,rank=False):
            ids=[p["id"] for p in ps]
            arr=dict(type="array",items=dict(type="string",enum=ids))
            props={"ids":{**arr,"minItems":3,"maxItems":3}} if rank else {"decision":dict(type="string",enum=["answer","reread","abstain"]),"value":dict(type="string"),"support":arr}
            schema=dict(type="object",properties=props,required=list(props),additionalProperties=False)
            prompt="<|im_start|>system\n"+(RANK if rank else VERIFY)+"<|im_end|>\n<|im_start|>user\n"+json.dumps(dict(question=q,observations=ps),ensure_ascii=False)+"<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
            key=hashlib.sha256((prompt+json.dumps(schema)).encode()).hexdigest()
            if key in cache:return (*cache[key],True)
            t=time.perf_counter();z=req("generate",dict(model=name,format=schema,raw=True,stream=False,prompt=prompt,options=dict(temperature=0,top_p=1,seed=1701,num_ctx=4096,num_gpu=99,num_predict=128)));elapsed=time.perf_counter()-t
            if z.get("prompt_eval_count",4097)+z.get("eval_count",0)>4096:raise ValueError("possible context truncation")
            try:pred=json.loads(z["response"]) if z.get("done_reason")=="stop" else None
            except ValueError:pred=None
            cf.write(json.dumps(dict(key=key,raw=z["response"],reason=z.get("done_reason"),seconds=elapsed,prompt_tokens=z.get("prompt_eval_count"),generated_tokens=z.get("eval_count")))+"\n")
            cache[key]=(pred,elapsed,key);return pred,elapsed,key,False
        for j,c in enumerate(cases):
            if time.monotonic()-start>48*60:raise TimeoutError("pre-registered time guard")
            q,p,g=c["query"],c["passages"],c["gold"]; ids=[v["id"] for v in p]; tx=[v["text"] for v in p]
            arms=["full","bm25","links","qwen_rank",*["ptr"+str(seed) for seed in SEEDS],"oracle"];rng.shuffle(arms)
            for arm in arms:
                t=time.perf_counter();rankkey=None;rt=0;rankhit=False
                if arm=="full":idx=list(range(6))
                elif arm=="oracle":
                    idx=[i for i in range(6) if ids[i] in g["support"]]; idx=(idx+[i for i in range(6) if i not in idx])[:3]
                elif arm=="qwen_rank":
                    zz,rt,rankkey,rankhit=model(q,p,True); ranked=zz.get("ids",[]) if isinstance(zz,dict) else []
                    idx=[ids.index(k) for k in ranked] if len(ranked)==3 and len(set(ranked))==3 and all(k in ids for k in ranked) else []
                elif arm.startswith("ptr"):idx=neural(nets[int(arm[3:])],q,tx)
                else:idx=lexical(q,tx,arm=="links")
                selection_s=time.perf_counter()-t if arm!="qwen_rank" else rt
                view=[p[i] for i in sorted(idx)];allowed=[s["id"] for s in view]
                zz,dt,key,hit=model(q,view) if view else (None,0,None,False)
                results=grade(zz,g,allowed)
                rf.write(json.dumps(dict(case=c["id"],bundle=c["bundle"],family=c["family"],variant=c["variant"],arm=arm,pick=allowed,pred=zz,key=key,rankkey=rankkey,rank_cache=rankhit,cache=hit,seconds=dt+selection_s,select_seconds=selection_s,hit=set(g["support"])<=set(allowed) if g["support"] else None,**results))+"\n")
            if (j+1)%8==0:print("cases",j+1,"/128; distinct generations",len(cache),flush=True)
        cf.close();rf.close()
    finally:
        try:req("generate",dict(model=name,keep_alive=0,stream=False))
        except OSError:pass
        server.terminate()
        try:server.wait(10)
        except subprocess.TimeoutExpired:server.kill();server.wait(6)
        stop.set();thread.join(5);log.close()
        dump(O/"shutdown.json",dict(peak_device_MiB=peak[0],device_after=gpu(),elapsed_seconds=time.monotonic()-start,compute_pids=subprocess.check_output(["nvidia-smi","--query-compute-apps=pid","--format=csv,noheader"],text=True).strip(),truncated="truncating input prompt" in (tmp/"ollama.log").read_text(errors="replace").lower()))
if __name__=="__main__":main()
