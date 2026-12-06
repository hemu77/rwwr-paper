"""Second calculation from recorded generations rather than the aggregate, including minimum context pairs."""
import csv, hashlib, json, re, statistics, sys
from pathlib import Path
from collections import Counter

def verify(out):
    m=json.loads((out/"manifest.json").read_bytes())
    stats=json.loads((out/"metrics.json").read_bytes())
    assert hashlib.sha256((out/"manifest.json").read_bytes()).hexdigest()==stats["manifest_sha256"]
    by=[{r["case"]:r for r in json.loads((out/f"pass{i}.json").read_bytes())["results"][1:]} for i in (0,1)]
    assert all(len(d)==136 and set(d)==set(m["ids"]) for d in by)
    pred={}; malformed=[]; unchanged={}
    for i,rs in enumerate(by):
        for tag,r in rs.items():
            k,a=tag.split(":"); mt=re.fullmatch(r"[\s`'\x22.]*([a-z]+)[\s`'\x22.]*",r["raw"],re.I)
            p=mt[1].lower() if mt and mt[1].lower() in m["menu"] and r["eog"] else "INVALID"
            if p=="INVALID":malformed.append([tag,i,r["raw"]])
            pred[k,a,i]=p
            if a=="examples":pred[k,"hybrid",i]=m["native"][k] or p
    cohorts={}
    for group in ("main","context"):
        keys=[k for k,v in m["bank"].items() if v["group"]==group]; cohorts[group]={}
        for a in ("plain","examples","hybrid"):
            checks=[[pred[k,a,i]==m["bank"][k]["gold"] for i in (0,1)] for k in keys]
            counts=[sum(t[i] for t in checks) for i in (0,1)]+[sum(all(t) for t in checks)]
            assert counts==stats["counts"][group][a]
            cohorts[group][a]=counts
            unchanged[group,a]=sum(pred[k,a,0]==pred[k,a,1] for k in keys)
    with (out/"decisions.csv").open(encoding="utf8",newline="") as f: records=list(csv.DictReader(f))
    assert len(records)==68 and all(pred[r["id"],a,i]==r[a+str(i)] for r in records for a in ("plain","examples","hybrid") for i in (0,1))
    assert all(m["prompts"]["0"][tag]!=m["prompts"]["1"][tag] for tag in m["ids"])
    pairs={a:sum(all(pred["p"+str(j)+suffix,a,i]==m["bank"]["p"+str(j)+suffix]["gold"]
                      for suffix in ("a","b") for i in (0,1)) for j in range(4)) for a in ("plain","examples","hybrid")}
    candidates=[]
    for r in records:
        gold=r["gold"];k=r["id"]; vs={pred[k,a,i] for a in ("plain","examples","hybrid") for i in (0,1)}
        if r["group"]=="main" and gold!="ask" and len(vs)==1 and gold not in vs and "INVALID" not in vs and k not in m["prior_exact_collisions"]:
            candidates.append(k)
    assert candidates==stats["stable_candidates"]
    misses={r["id"]:{k:r[k] for k in ("text","state","gold","plain0","plain1","examples0","examples1","hybrid0","hybrid1")} for r in records if not all(r["hybrid"+str(i)]==r["gold"] for i in (0,1))}
    summ=dict(counts=cohorts,context_pairs_robust=pairs,format_errors=len(malformed),stable_candidates=candidates,hybrid_misses=misses,
              native_covered=sum(bool(x) for x in m["native"].values()),
              native_wrong=[k for k,v in m["native"].items() if v and v!=m["bank"][k]["gold"]],
              median_ms=stats["medians_ms"],peak_mib=max(p["peak_mib"] for p in stats["peak"]))
    (out/"verified.json").write_text(json.dumps(summ,indent=2))
    print(json.dumps(summ,indent=2))
if __name__=="__main__":verify(Path(sys.argv[1]))
