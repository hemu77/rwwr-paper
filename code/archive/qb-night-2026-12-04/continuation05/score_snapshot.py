"""Key-joined observed outputs only. A missing block stays missing; never count errors as abstention."""
import argparse,base64,gzip,hashlib,json,sys,itertools
from collections import Counter,defaultdict
from pathlib import Path
P=Path(__file__).resolve().parent;R=P.parent;sys.path.insert(0,str(R/"release/qb-night"))
from score_exact import score,unique
from stats import report,partnered
from requests_grid import ARMS
sys.path.insert(0,str(R/"serving03"))
from guest_run import logical as external_logical
from wire import render
def rd(p):return json.loads(p.read_bytes())
def transport(path):
    head,enc=path.read_text().splitlines();z=base64.b64decode(enc,validate=True);assert hashlib.sha256(z).hexdigest()==head
    return json.loads(gzip.decompress(z)),head
def external_score(raw,stop,gold):
    if stop not in ("stop","eos"):return "truncated"
    try:obj=json.loads(raw,object_pairs_hook=unique)
    except (ValueError,TypeError):return "malformed"
    if type(obj) is not dict or set(obj)!={"answer"} or type(obj["answer"]) is not str or not obj["answer"].strip():return "malformed"
    ans=obj["answer"]
    if isinstance(gold,list):
        parts=[p.strip() for p in ans.split(" | ")]
        ok=len(parts)==len(set(parts))==len(gold) and set(parts)==set(gold)
    else:ok=ans==gold
    return "correct" if ok else ("unnecessary_abstention" if ans=="UNKNOWN" else "incorrect")
def summarize(file):
    assets,h=transport(file);fr=P/"freeze-B"
    views={r["id"]:r for r in rd(fr/"natural-views.json")};key={r["id"]:r for r in rd(fr/"natural-private-key.json")}
    ext={r["id"]:r for r in rd(P/"external-restricted-key.json")};exitkey={r["id"]:r for r in rd(R/"serving03/exit-restricted-key.json")}
    assert len(views)==len(key)==532 and len(ext)==600 and len(exitkey)==48
    requests=rd(fr/"natural-requests.json")+rd(R/"serving03/exit-requests.json")+[
        external_logical(r,s,g) for r in rd(P/"external-requests.json") for s in (False,True) for g in (False,True)]
    frozen={(r["id"],r["arm"]):r for r in requests};assert len(frozen)==len(requests)
    baseids=sorted({r["lineage"] for r in key.values()});by_model={};total=0
    for fn,contents in assets.items():
        if not fn.endswith(".jsonl"):continue
        tbl=fn.removesuffix(".jsonl");natural="-natural-" in tbl;seen={};outages=Counter();status=defaultdict(Counter);bylc=defaultdict(dict)
        for l in contents.splitlines():
            x=json.loads(l);i=x["id"];arm=x["arm"];k=(i,arm)
            assert i in (key if natural else (ext if i in ext else exitkey))
            assert x["logical_sha256"]==frozen[k]["logical_sha256"]
            if "reply" not in x:outages[x.get("error","unavailable")]+=1;continue
            assert k not in seen,"duplicate completed dispatch";seen[k]=1
            rep=x["reply"]
            fam=next(f for f in ("qwen3-4b","qwen35-4b","ministral3-3b-instruct") if tbl.startswith(f+"-"))
            backend="llamacpp-q4_k_m" if "-q4-" in tbl else "vllm-bf16"
            on=tbl.endswith("-on")
            assert rep["server_model"]=="qb05-"+fam+("-q4" if backend.startswith("llama") else "")
            assert x["wire_sha256"]==render(frozen[k],backend,fam,rep["server_model"],on,1024 if on else 160)["wire_sha256"]
            if natural:
                v=views[i];g=key[i];cur,old=[next(s["text"] for s in v["records"] if s["status"]==role) for role in ("current","archived")]
                graded=score(rep["raw"],rep["stop"],cur,old,g["gold"]);kind=graded["kind"];bylc[arm,g["lineage"]][g["view"]]=graded["exact"]
                status[arm][kind]+=1
            else:
                if i in ext:
                    ex=ext[i];kind=external_score(rep["raw"],rep["stop"],ex["answer"]);status["/".join([ex["dataset"],ex["subset"],arm])][kind]+=1
                else:
                    assert arm=="host_exit_packet";g=exitkey[i];kind=external_score(rep["raw"],rep["stop"],g["gold"]);status["exit/"+g["historical_group"]][kind]+=1
        total+=len(seen);result={"unique_model_replies":len(seen),"transport_error_attempts":dict(outages),"outcomes":dict(status)}
        if natural:
            completed=[a.name for a in ARMS if sum((i,a.name) in seen for i in key)==len(key)]
            result["complete_arms"]=completed
            result["allviews_complete_arms"]={a:{"all_correct":sum(all(bylc[a,i].values()) for i in baseids),"denom":len(baseids)} for a in completed}
            if {"f1p1g1","f1p0g0"}<=set(completed):
                result["paired_full_vs_filter"]=report([(all(bylc["f1p0g0",i].values()),all(bylc["f1p1g1",i].values())) for i in baseids])
        by_model[tbl]=result
    return dict(status="interim checkpoint; not a three-reader final table",sha256_transport=h,total_unique_replies=total,observed=by_model)
if __name__=="__main__":
    import sys
    obj=summarize(Path(sys.argv[1]));path=P/("interim-"+obj["sha256_transport"][:12]+".json");b=(json.dumps(obj,indent=2,sort_keys=True)+"\n").encode()
    if path.exists():assert path.read_bytes()==b
    else:
        with path.open("xb") as f:f.write(b)
    print({k:v["unique_model_replies"] for k,v in obj["observed"].items()})
