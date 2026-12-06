"""Independent re-score serialized raw completions, including authorization/error cases."""
import collections, hashlib, json, random, sys, unicodedata
from pathlib import Path
o=Path(sys.argv[1]);read=lambda n:json.loads((o/n).read_text())
records=lambda n:[json.loads(x) for x in (o/n).read_text().splitlines()]
calls={x["key"]:x for x in records("calls.jsonl")};cases={c["id"]:c for c in read("heldout.json")}
rows=records("rows.jsonl");s=read("summary.json"); marks=collections.defaultdict(dict)
def canon(x):return " ".join(unicodedata.normalize("NFKC",x).casefold().split())
for r in rows:
    c=cases[r["case"]];g=c["gold"];z=None
    if r["key"] and calls[r["key"]]["reason"]=="stop":
        try:z=json.loads(calls[r["key"]]["raw"])
        except ValueError:pass
    assert z==r["pred"]
    allowed=set(r["pick"])
    valid=isinstance(z,dict) and z.get("decision") in {"answer","reread","abstain"} and isinstance(z.get("value"),str) and isinstance(z.get("support"),list)
    if valid:valid=len(set(z["support"]))==len(z["support"]) and set(z["support"])<=allowed
    dv=bool(valid and z["decision"]==g["decision"] and canon(z["value"])==canon(g["value"]))
    strict=bool(dv and set(z["support"])==set(g["support"]))  # every independent label has nonempty support
    assert strict==r["strict"] and dv==r["dv"] and bool(not valid)==r["invalid"]
    assert allowed<={p["id"] for p in c["passages"]}
    marks[r["arm"]][r["case"]]=(strict,dv,r["answered"])
for a,m in marks.items():
    groups=collections.defaultdict(list)
    for k,v in m.items():groups[cases[k]["bundle"]].append(v[0])
    assert len(m)==128 and len(groups)==32 and all(len(x)==4 for x in groups.values())
    assert sum(all(v) for v in groups.values())==s["metrics"][a]["bundle"]
base=s["best"]; k=min(sum(z[2] for z in marks[a].values()) for a in ("ptr17",base))
coverage={}
for a in ("ptr17",base):
    answered=[i for i,z in marks[a].items() if z[2]]
    def priority(i):
        c=cases[i];return hashlib.sha256(json.dumps([c["query"],c["passages"]],sort_keys=True).encode()).digest()
    chosen=sorted(answered,key=priority)[:k]
    coverage[a]={"at_coverage":k,"total":128,"strict_correct":sum(marks[a][i][0] for i in chosen),"value_correct":sum(marks[a][i][1] for i in chosen)}
summary=dict(rows_verified=len(rows),joined_unique_calls=len(calls),identical_bundle_score=True,blind_thinning=coverage,
  note="Supplemental equal answer count via SHA256(public query and displayed packet); this tie-break is label blind, not a calibrated confidence curve.")
with (o/"independent-recount.json").open("x") as f:json.dump(summary,f,indent=2)
print("RECOUNT",summary,flush=True)
