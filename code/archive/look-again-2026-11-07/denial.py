"""Secondary sham-controlled passage denial; never rewrites primary results or Qwen."""
import collections, hashlib, json, os, random, socket, subprocess, sys, tempfile, time, urllib.request
from pathlib import Path
from study import SHA, VERIFY, grade, name

O=Path(sys.argv[1]).resolve()
assert O.parent.name=="look-again-blind-01" and json.loads((O/"stock.json").read_text())["sha"]==SHA
cases=json.loads((O/"heldout.json").read_text())
intact=[c for c in cases if c["variant"]=="intact"];assert len(intact)==32
modelstore=[p for p in Path(tempfile.gettempdir()).glob("look-again-*/models") if (p/"manifests").exists()]
assert len(modelstore)==1
with socket.socket() as s:
    s.bind(("127.0.0.1",0));host="127.0.0.1:"+str(s.getsockname()[1])
env={**os.environ,"OLLAMA_HOST":host,"OLLAMA_MODELS":str(modelstore[0]),"OLLAMA_NO_CLOUD":"1","OLLAMA_NUM_PARALLEL":"1"}
def call(ep,p=None):
    r=urllib.request.Request("http://"+host+"/api/"+ep,data=None if p is None else json.dumps(p).encode(),headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(r,timeout=60) as f:return json.load(f)
rows=[];r=random.Random(903);r.shuffle(intact)
log=(O/"denial-ollama.log").open("xb")
svc=subprocess.Popen(["ollama","serve"],env=env,stdout=log,stderr=subprocess.STDOUT)
try:
    for _ in range(50):
        try:call("version");break
        except OSError:time.sleep(.4)
    else:raise RuntimeError("server unavailable")
    with (O/"denial.jsonl").open("x",buffering=1) as f:
        for c in intact:
            p=c["passages"];g=c["gold"];assert g["decision"]=="answer" and g["support"]
            arms=["sham","denied"];r.shuffle(arms)
            for arm in arms:
                candidates=sorted(v["id"] for v in p if (v["id"] in g["support"])==(arm=="denied"))
                rm=r.choice(candidates); view=[v for v in p if v["id"]!=rm]; ids=[v["id"] for v in view]
                props={"decision":dict(type="string",enum=["answer","reread","abstain"]),"value":dict(type="string"),"support":dict(type="array",items=dict(type="string",enum=ids))}
                schema=dict(type="object",properties=props,required=list(props),additionalProperties=False)
                prompt="<|im_start|>system\n"+VERIFY+"<|im_end|>\n<|im_start|>user\n"+json.dumps(dict(question=c["query"],observations=view),ensure_ascii=False)+"<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
                t=time.monotonic();z=call("generate",dict(model=name,format=schema,raw=True,stream=False,prompt=prompt,options=dict(temperature=0,top_p=1,seed=1701,num_ctx=4096,num_gpu=99,num_predict=128)))
                try:pred=json.loads(z["response"]) if z["done_reason"]=="stop" else None
                except ValueError:pred=None
                score=grade(pred,g,ids);row=dict(case=c["id"],bundle=c["bundle"],arm=arm,removed=rm,family=c["family"],gold=g,pred=pred,raw=z["response"],reason=z["done_reason"],seconds=time.monotonic()-t,**score)
                rows.append(row);f.write(json.dumps(row)+"\n")
            if len(rows)%16==0:print("denial/sham",len(rows),"/64",flush=True)
    counts={a:{k:sum(z[k] for z in rows if z["arm"]==a) for k in ["strict","dv","answered","invalid"]} for a in arms}
    with (O/"denial-summary.json").open("x") as f:json.dump(counts,f)
    print("DENIAL",counts,flush=True)
finally:
    try:call("generate",dict(model=name,keep_alive=0,stream=False))
    finally:
        svc.terminate()
        try:svc.wait(timeout=10)
        except subprocess.TimeoutExpired:svc.kill();svc.wait(6)
        log.close()
        print("RELEASE",subprocess.check_output(["nvidia-smi","--query-compute-apps=pid","--format=csv,noheader"],text=True).strip() or "idle",flush=True)
