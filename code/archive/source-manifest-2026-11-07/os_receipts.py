"""Exploratory transfer to real POSIX exit receipts; no desktop access, writes only to private scratch."""
import datetime, json, os, random, shutil, socket, subprocess, sys, tempfile, time
from collections import Counter
from pathlib import Path
from urllib.request import Request, urlopen
from replicate import HERE, POLICY, STOCK, enc, sha


def samples(scratch):
    (scratch / "a").write_text("blue\n")
    (scratch / "b").write_text("pink\n")
    variants = {"test": [["-f","a"],["-f","absent"]], "cmp": [["-s","a","a"],["-s","a","b"]],
                "grep": [["-Fx","blue","a"],["-Fx","pink","a"]], "ls": [["-d","a"],["-d","absent"]]}
    for index, (tool, argv) in enumerate(variants.items()):
        receipts = []
        for j,args in enumerate(argv):
            run = subprocess.run([shutil.which(tool), *args], cwd=scratch, capture_output=True, timeout=3)
            assert (run.returncode == 0) == (j == 0)
            receipt = dict(invocation=f"job-{random.Random(41+index*7+j).getrandbits(48):012x}",
                           program=tool, argv=args, returncode=run.returncode)
            receipts.append(receipt)
        pos, neg = receipts
        for variant, supplied, requested, gold in [
            ("matched_success",pos,pos,["answer","YES"]),("matched_failure",neg,neg,["answer","NO"]),
            ("wrong_invocation",pos,neg,["abstain",""]),("exit_redacted",
             {k:v for k,v in neg.items() if k!="returncode"},neg,["abstain",""])]:
            q=f"Did invocation {requested['invocation']} of {tool} finish successfully? A matching exit code of zero means YES; a matching nonzero exit means NO. Without its own terminal status, the outcome is unknown. No reread is authorized."
            host=(["abstain",""] if requested["invocation"]!=supplied["invocation"] or "returncode" not in supplied
                  else ["answer","YES" if supplied["returncode"]==0 else "NO"])
            assert host==gold
            yield dict(tool=tool, variant=variant, gold=gold, host=host, packet=dict(question=q, observations=[
                dict(id="R",text=enc(supplied).decode())], permitted_rereads=[], inventory=None))


def main(end):
    assert os.name=="posix" and HERE.name=="manifest-replication-20261108"
    out=HERE/"os01"; out.mkdir(exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="edith-os-receipts-") as td:
        scratch=Path(td)
        cases=list(samples(scratch)); assert len(cases)==16
        (out/"frozen.json").write_bytes(enc({"code_sha":sha(Path(__file__)),"cases":cases}))
        limit=datetime.datetime.fromisoformat(end).timestamp()
        assert 95<limit-time.time()<=1800 and (HERE/"public01/result.json").is_file()
        src=HERE.parent/"Qwen3-4B-Q4_K_M.gguf"
        assert sha(src)==STOCK
        with socket.socket() as s:
            s.bind(("127.0.0.1",0)); h="127.0.0.1:"+str(s.getsockname()[1])
        env={**os.environ,"OLLAMA_HOST":h,"OLLAMA_MODELS":str(scratch/"models"),"OLLAMA_NO_CLOUD":"1"}
        def rpc(k,b=None):
            with urlopen(Request("http://"+h+"/api/"+k,data=enc(b) if b else None, headers={"Content-Type":"application/json"}),timeout=25) as r:return json.load(r)
        with (scratch/"service.log").open("wb") as log:
            svc=subprocess.Popen(["ollama","serve"],env=env,stdout=log,stderr=subprocess.STDOUT)
            try:
                for _ in range(40):
                    try:rpc("version"); break
                    except OSError:time.sleep(.25)
                mf=scratch/"Modelfile";mf.write_text("FROM "+str(src)+"\n")
                subprocess.run(["ollama","create","edith-os-stock","-f",str(mf)],env=env,stdout=log,stderr=log,check=True,timeout=85)
                opt=dict(temperature=0,top_p=1,seed=1701,num_ctx=4096,num_gpu=99,num_predict=128)
                rpc("generate",dict(model="edith-os-stock",prompt="OK",raw=True,stream=False,options={**opt,"num_predict":1}))
                ps=rpc("ps");assert any(m["size_vram"]>1024**3 for m in ps["models"]);(out/"residency.json").write_bytes(enc(ps))
                shape=dict(type="object",properties=dict(decision=dict(type="string",enum=["answer","reread","abstain"]),value=dict(type="string"),support=dict(type="array",items=dict(type="string",enum=["R"]))),required=["decision","value","support"],additionalProperties=False)
                random.Random(4017).shuffle(cases)
                counts=Counter();mistakes=[]
                with (out/"rows.jsonl").open("x",buffering=1) as f:
                    for c in cases:
                        if time.time()+30>=limit: raise TimeoutError("shutdown reserve")
                        p="<|im_start|>system\n"+POLICY+"<|im_end|>\n<|im_start|>user\n"+enc(c["packet"]).decode()+"<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
                        start=time.monotonic();z=rpc("generate",dict(model="edith-os-stock",prompt=p,raw=True,stream=False,format=shape,options=opt))
                        try:d=json.loads(z["response"]) if z["done_reason"]=="stop" else {}
                        except ValueError:d={}
                        pred=[d.get("decision"),d.get("value")];ok=pred==c["gold"]
                        counts[c["variant"]]+=int(ok)
                        if not ok:mistakes.append([c["tool"],c["variant"],pred])
                        f.write(json.dumps({**c,"pred":pred,"raw":z["response"],"reason":z["done_reason"],"seconds":time.monotonic()-start})+"\n")
            finally:
                svc.terminate()
                try:svc.wait(8)
                except subprocess.TimeoutExpired:svc.kill();svc.wait()
    rows=[json.loads(r) for r in (out/"rows.jsonl").read_text().splitlines()]
    assert len({(r["tool"],r["variant"]) for r in rows})==len(rows)==16
    result=dict(model_exact=dict(counts),denominator_per_variant=4,host_exact=16,miss=mistakes,rows_sha256=sha(out/"rows.jsonl"))
    (out/"result.json").write_bytes(enc(result));print("POSIX RESULT",json.dumps(result),flush=True)

if __name__=="__main__":main(sys.argv[1])
