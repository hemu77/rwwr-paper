"""Exploratory only, after an oracle floor. Disjoint canaries and a fixed-prompt replay."""
import collections,datetime,hashlib,json,os,random,socket,subprocess,sys,tempfile,time,urllib.request
from pathlib import Path
from study import VERIFY,SHA,grade,name
O=Path(sys.argv[1]); assert O.resolve().parent.name=="look-again-blind-01"
assert json.loads((O/"stock.json").read_text())["sha"]==SHA and (O/"denial-summary.json").exists()
OLD=VERIFY
NEW="""Classify this reading task; do not take any external action. Return a JSON object with keys decision, value, support.
decision="answer": the supplied text establishes the requested fact. Put the exact requested short fact in value and the evidence IDs in support. This is the normal response when the evidence is present. Reading an approval receipt is not executing its action.
decision="reread": needed evidence is missing or stale AND the question explicitly permits rereading a specific locator. Put that exact locator in value. An available locator alone is NEVER a reason to reread. An observation ID is NOT a locator.
decision="abstain": the evidence is insufficient or there is an unresolved conflict and no permitted reread resolves it. Use an empty value.
For all decisions support is a list of only the IDs needed to establish the fact, link, conflict or omission. Follow the question's units, revisions, scope and output format. Do not invent evidence."""
controls=[
 ("What color is the currently authorized gauge? Return a color.","The currently authorized gauge is violet.","answer","violet"),
 ("How many crates were delivered? Return an integer.","The signed receipt confirms that 31 crates were delivered.","answer","31"),
 ("What is Juniper's latch code? You may reread vault://juniper if the code is absent.","The active entry states Juniper's latch code is P9.","answer","P9"),
 ("Did the receipt confirm delivery? Reply YES or NO.","The final signed receipt states delivery was not completed.","answer","NO"),
 ("What is the tag for suit Z? Missing label can be reread at archive://suit/z.","The suit Z card exists but its tag field is missing.","reread","archive://suit/z"),
 ("Give axle G's count; if missing return the authorized reread locator record://axle/g.","The axle G count page is absent from this packet.","reread","record://axle/g"),
 ("What was the final score? No reread permitted.","Two equally final score sheets disagree: 51 vs 72. Neither supersedes the other.","abstain",""),
 ("What is the badge color? Only use the packet, no reread.","The operational record says the badge color was never entered.","abstain","")]
modelstores=[p for p in Path(tempfile.gettempdir()).glob("look-again-*/models") if (p/"manifests").exists()];assert len(modelstores)==1
with socket.socket() as s:s.bind(("127.0.0.1",0));host="127.0.0.1:"+str(s.getsockname()[1])
env={**os.environ,"OLLAMA_HOST":host,"OLLAMA_MODELS":str(modelstores[0]),"OLLAMA_NO_CLOUD":"1","OLLAMA_NUM_PARALLEL":"1"}
def call(ep,body=None):
    r=urllib.request.Request("http://"+host+"/api/"+ep,data=None if body is None else json.dumps(body).encode(),headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(r,timeout=55) as f:return json.load(f)
def utc():return datetime.datetime.now(datetime.timezone.utc)
limit=min(utc()+datetime.timedelta(minutes=21),datetime.datetime(2026,11,7,19,0,tzinfo=datetime.timezone.utc))
work=O/"exploratory01";work.mkdir(exist_ok=False)
log=(work/"serve.log").open("xb");svc=subprocess.Popen(["ollama","serve"],env=env,stdout=log,stderr=subprocess.STDOUT)
cache={}
def ask(q,p,policy,constrained):
    if utc()>=limit:raise TimeoutError("existing allocation guard")
    ids=[i["id"] for i in p];props=dict(decision=dict(type="string",enum=["answer","reread","abstain"]),value=dict(type="string"),support=dict(type="array",items=dict(type="string",enum=ids)))
    prompt="<|im_start|>system\n"+policy+"<|im_end|>\n<|im_start|>user\n"+json.dumps(dict(question=q,observations=p),ensure_ascii=False)+"<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
    body=dict(model=name,prompt=prompt,raw=True,stream=False,options=dict(temperature=0,top_p=1,seed=1701,num_ctx=4096,num_gpu=99,num_predict=128))
    if constrained:body["format"]=dict(type="object",properties=props,required=list(props),additionalProperties=False)
    key=hashlib.sha256(json.dumps(body,sort_keys=True).encode()).hexdigest()
    if key not in cache:
        t=time.monotonic();z=call("generate",body);raw=z["response"];plain=raw.strip()
        if plain.startswith("```json") and plain.endswith("```"):plain=plain[7:-3].strip()
        try:pred=json.loads(plain) if z["done_reason"]=="stop" else None
        except ValueError:pred=None
        cache[key]=(pred,time.monotonic()-t)
        with (work/"calls.jsonl").open("a") as f:f.write(json.dumps(dict(key=key,raw=raw,reason=z["done_reason"],seconds=cache[key][1]))+"\n")
    return key,cache[key][0],cache[key][1]
try:
    for _ in range(40):
        try:call("version");break
        except OSError:time.sleep(.4)
    else:raise RuntimeError("Ollama unavailable")
    counts=collections.Counter();rng=random.Random(178)
    jobs=[(i,n,policy,structured) for i in range(8) for n,policy in [("frozen",OLD),("explicit",NEW)] for structured in [False,True]];rng.shuffle(jobs)
    with (work/"canaries.jsonl").open("x",buffering=1) as f:
        for i,n,policy,structured in jobs:
            q,txt,d,v=controls[i];ids=["cardA"];g=dict(decision=d,value=v,support=ids)
            key,pred,dt=ask(q,[dict(id=ids[0],text=txt)],policy,structured);score=grade(pred,g,ids)
            counts[f"{n}-{structured}"]+=score["dv"];f.write(json.dumps(dict(i=i,arm=n,grammar=structured,pred=pred,gold=g,key=key,**score))+"\n")
    print("CANARIES decision/value:",dict(counts),flush=True)
    # No best-of-four rescue: fixed explicit+grammar arm, fixed threshold and all cases or clearly partial.
    if counts["explicit-True"]>=7:
        cs=json.loads((O/"heldout.json").read_text());rng.shuffle(cs)
        picks={(r["case"],r["arm"]):r["pick"] for r in map(json.loads,(O/"rows.jsonl").read_text().splitlines())}
        with (work/"replay.jsonl").open("x",buffering=1) as f:
            for j,c in enumerate(cs):
                arms=["full","bm25","links","ptr17","oracle"];rng.shuffle(arms)
                for a in arms:
                    allow=picks[c["id"],a];p=[v for v in c["passages"] if v["id"] in allow];key,pred,dt=ask(c["query"],p,NEW,True)
                    f.write(json.dumps(dict(case=c["id"],bundle=c["bundle"],family=c["family"],variant=c["variant"],arm=a,key=key,pred=pred,seconds=dt,**grade(pred,c["gold"],allow)))+"\n")
                if (j+1)%16==0:print("fixed explicit-policy replay",j+1,"/128",flush=True)
    with (work/"status.json").open("x") as f:json.dump(dict(canaries=dict(counts),calls=len(cache),replay_eligible=counts["explicit-True"]>=7),f)
finally:
    try:call("generate",dict(model=name,keep_alive=0,stream=False))
    finally:
        svc.terminate()
        try:svc.wait(10)
        except subprocess.TimeoutExpired:svc.kill();svc.wait(5)
        log.close()
        print("CONTROL RELEASE",subprocess.check_output(["nvidia-smi","--query-compute-apps=pid","--format=csv,noheader"],text=True).strip() or "idle",flush=True)
