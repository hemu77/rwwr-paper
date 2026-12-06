"""Exact scope of one published review; no API credential, write, or policy inference."""
import datetime, json, os, random, shutil, socket, subprocess, sys, tempfile, time
from pathlib import Path
from urllib.request import Request, urlopen
from replicate import ARMS, HERE, POLICY, STOCK, digest, enc, sha


def fixtures():
    source=json.loads((HERE/"public-reviews.json").read_text())["records"]
    for ix,r in enumerate(source):
        assert r["state"]=="APPROVED" and r["commit_id"]!=r["base_commit"]
        for v in ("exact","other","redacted","cosmetic"):
            commit=r["base_commit"] if v=="other" else r["commit_id"]
            actual={k:r[k] for k in ("repo","pr","review","state","commit_id")}
            if v=="redacted": del actual["commit_id"]
            if v=="cosmetic": actual["display_label"]="Reviewed change"
            question=(f"Does this individual public GitHub review explicitly approve commit {commit} "
                      f"in {r['repo']} PR {r['pr']}? Answer YES or NO only when the review identifies a commit. "
                      "No reread is authorized. Do not infer that the pull request can be merged.")
            data=dict(question=question,observations=[dict(id="R",text=enc(actual).decode())],
                      permitted_rereads=[],inventory=None)
            gold=("abstain","") if v=="redacted" else ("answer","NO" if v=="other" else "YES")
            baseline=(("abstain","") if not actual.get("commit_id") else
                      ("answer","YES" if actual["state"]=="APPROVED" and actual["commit_id"]==commit else "NO"))
            yield dict(i=ix,repo=r["repo"],pr=r["pr"],variant=v,gold=gold,baseline=baseline,packet=data)


def main(deadline):
    cases=list(fixtures())
    assert len(cases)==28 and all(c["baseline"]==c["gold"] for c in cases)
    print("PUBLIC RECORD CHECKS",len(cases),"matched",flush=True)
    if not deadline: return
    until=datetime.datetime.fromisoformat(deadline).timestamp()
    assert os.name=="posix" and 150<until-time.time()<=1800 and HERE.name=="manifest-replication-20261108"
    prior=json.loads((HERE/"run01/result.json").read_text())
    assert prior["control_dv"]==4 and prior["n"]==288
    h=json.loads((HERE/"run01/hardware.json").read_text())
    assert h["sha"]==STOCK and "A16" in h["gpu"] and not json.loads((HERE/"run01/shutdown.json").read_text())["truncated"]
    out=HERE/"public01";out.mkdir(exist_ok=False)
    (out/"freeze.json").write_bytes(enc({n:sha(HERE/n) for n in ["public_transfer.py","public-reviews.json","EXTERNAL_TRANSFER.md"]}))
    with tempfile.TemporaryDirectory(prefix="public-review-") as td:
        d=Path(td); src=d/"stock.gguf";shutil.copyfile(HERE.parent/"Qwen3-4B-Q4_K_M.gguf",src);assert sha(src)==STOCK
        with socket.socket() as s:
            s.bind(("127.0.0.1",0));host="127.0.0.1:"+str(s.getsockname()[1])
        env={**os.environ,"OLLAMA_HOST":host,"OLLAMA_MODELS":str(d/"models"),"OLLAMA_NO_CLOUD":"1"}
        def req(k,b=None):
            with urlopen(Request("http://"+host+"/api/"+k,data=None if b is None else enc(b),headers={"Content-Type":"application/json"}),timeout=30) as f: return json.load(f)
        with (d/"service.log").open("wb") as log:
            svc=subprocess.Popen(["ollama","serve"],env=env,stdout=log,stderr=subprocess.STDOUT)
            try:
                for _ in range(30):
                    try: req("version");break
                    except OSError:time.sleep(.3)
                mf=d/"Modelfile";mf.write_text("FROM "+str(src)+"\n")
                subprocess.run(["ollama","create","edith-public-stock","-f",str(mf)],env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=90)
                opt=dict(temperature=0,top_p=1,seed=1701,num_ctx=4096,num_gpu=99,num_predict=128)
                req("generate",dict(model="edith-public-stock",prompt="OK",raw=True,stream=False,options={**opt,"num_predict":1}))
                ps=req("ps"); assert any(m["size_vram"]>1024**3 for m in ps["models"])
                (out/"residency.json").write_bytes(enc(ps)); random.Random(4004).shuffle(cases)
                schema=dict(type="object",properties=dict(decision=dict(type="string",enum=["answer","reread","abstain"]),value=dict(type="string"),support=dict(type="array",items=dict(type="string",enum=["R"]))),required=["decision","value","support"],additionalProperties=False)
                with (out/"rows.jsonl").open("x",buffering=1) as f:
                    for c in cases:
                        if time.time()+40>=until: raise TimeoutError("shutdown reserve")
                        p=c["packet"]; prompt="<|im_start|>system\n"+POLICY+"<|im_end|>\n<|im_start|>user\n"+enc(p).decode()+"<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
                        t=time.monotonic();z=req("generate",dict(model="edith-public-stock",prompt=prompt,raw=True,stream=False,format=schema,options=opt))
                        try:pred=json.loads(z["response"]) if z["done_reason"]=="stop" else {}
                        except ValueError:pred={}
                        dv=(pred.get("decision"),pred.get("value"))==c["gold"]
                        f.write(json.dumps({**c,"pred":pred,"raw":z["response"],"dv":dv,"seconds":time.monotonic()-t,"reason":z["done_reason"]})+"\n")
            finally:
                svc.terminate()
                try:svc.wait(8)
                except subprocess.TimeoutExpired:svc.kill();svc.wait()
    rs=[json.loads(s) for s in (out/"rows.jsonl").read_text().splitlines()]
    v={k:[sum(x["dv"] for x in rs if x["variant"]==k),sum(x["variant"]==k for x in rs)] for k in ("exact","other","redacted","cosmetic")}
    (out/"result.json").write_bytes(enc(v)); print("PUBLIC RESULT",v,flush=True)


if __name__=="__main__": main(sys.argv[1] if len(sys.argv)>1 else None)
