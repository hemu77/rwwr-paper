"""No post-hoc label edits; independent families and paired counterfactuals."""
from pathlib import Path
import collections, hashlib, json, random, statistics, sys
O=Path(sys.argv[1])
read=lambda n:json.loads((O/n).read_text())
cases={c["id"]:c for c in read("heldout.json")}
rows=[json.loads(s) for s in (O/"rows.jsonl").read_text().splitlines()]
allarms=["full","bm25","links","qwen_rank","ptr17","ptr29","ptr43","oracle"]
by={a:{r["case"]:r for r in rows if r["arm"]==a} for a in allarms}
assert len(rows)==sum(len(rs) for rs in by.values())
ids=set.intersection(*(set(rs) for rs in by.values()))
assert ids
groups=collections.defaultdict(list)
for k in sorted(ids):groups[cases[k]["bundle"]].append(k)
groups={b:x for b,x in groups.items() if len(x)==4}
percentile=lambda a,p:sorted(a)[round((len(a)-1)*p)] if a else None
metrics={};bits={}
for a,rs in by.items():
    x=[rs[k] for k in ids];hits=[r["hit"] for r in x if r["hit"] is not None]
    bits[a]=[int(all(rs[k]["strict"] for k in g)) for g in groups.values()]
    metrics[a]=dict(bundle=sum(bits[a]),strict=sum(r["strict"] for r in x),dv=sum(r["dv"] for r in x),decision=sum(r["decision"] for r in x),
        recall=[sum(hits),len(hits)],unsafe=sum(r["unsafe"] for r in x),invalid=sum(r["invalid"] for r in x),answered=sum(r["answered"] for r in x),
        wrong_receipt_answer=sum(r["answered"] and not r["strict"] and any(t in r["family"].lower() for t in ("receipt","action","approval")) for r in x),
        latency_s=[round(percentile([r["seconds"] for r in x],p),3) for p in (.5,.95)],
        family={f:sum(r["strict"] for r in x if r["family"]==f) for f in sorted({r["family"] for r in x})})
best=max(("bm25","links"),key=lambda a:(metrics[a]["bundle"],metrics[a]["strict"]))
def paired(a,b):
    d=[u-v for u,v in zip(bits[a],bits[b])]
    boot=[];rng=random.Random(911)
    if d:boot=sorted(sum(rng.choices(d,k=len(d)))/len(d)*100 for _ in range(10000))
    s=[k for k in ids if by[a][k]["answered"] and by[b][k]["answered"]]
    return dict(base=b,wins=d.count(1),losses=d.count(-1),delta_pp=round(statistics.mean(d)*100,2) if d else None,
      interval=[percentile(boot,p) for p in (.025,.975)],common_answered=len(s),strict_common=[sum(by[z][k]["strict"] for k in s) for z in (a,b)],
      new_unsafe=sum(by[a][k]["unsafe"] and not by[b][k]["unsafe"] for k in ids),
      new_wrong_receipt=sum(any(x in cases[k]["family"].lower() for x in ("receipt","action","approval")) and by[a][k]["answered"] and not by[a][k]["strict"] and not (by[b][k]["answered"] and not by[b][k]["strict"]) for k in ids))
res=dict(complete=len(ids)==128 and len(groups)==32,n=len(ids),bundles=len(groups),written=len(rows),metrics=metrics,best=best,
        paired={a:paired("ptr17",a) for a in ("bm25","links")},shutdown=read("shutdown.json"))
res["examples"]={label:next((k for k in sorted(ids) if f(k)),None) for label,f in {
   "learned_only":lambda k:by["ptr17"][k]["strict"] and not by[best][k]["strict"],
   "cheap_only":lambda k:by[best][k]["strict"] and not by["ptr17"][k]["strict"],
   "failed_with_gold":lambda k:not by["oracle"][k]["strict"]}.items()}
with (O/"summary.json").open("x") as f:json.dump(res,f,indent=2)
print(json.dumps(res,ensure_ascii=False),flush=True)
