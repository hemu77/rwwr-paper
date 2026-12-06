"""Build the presentation tables from verified per-call output. No inference and no external I/O."""
import csv
import hashlib
import json
import math
import statistics
import sys
from collections import Counter
from pathlib import Path

from fresh_desktop_gate_20261104 import BASE, MEM, NONE, PAIRS
from source_guard_shadow import bound_proposal

def main(out):
    root=Path(__file__).resolve().parent
    assert out.parent.resolve()==root and (out/"verified.json").is_file()
    manifest=json.loads((out/"manifest.json").read_bytes())
    verified=json.loads((out/"verified.json").read_bytes())
    rows=list(csv.DictReader((out/"decisions.csv").open(encoding="utf8",newline="")))
    arms=["plain","examples","hybrid","guard"]
    states={BASE:(True,2),BASE.replace("Personal session.","Research session."):(True,2),
            MEM:(False,0),NONE:(False,0),PAIRS[0][1]:(True,0),PAIRS[1][1]:(False,2),
            PAIRS[2][1]:(True,0),PAIRS[3][1]:(True,0)}
    for r in rows:
        cur,pins=states[r["state"]]
        for i in (0,1): r[f"guard{i}"]=bound_proposal(r[f"hybrid{i}"],current=cur,pins=pins)
    def robust(r,a): return r[a+"0"]==r[a+"1"]==r["gold"]
    def repeat(r,a): return r[a+"0"]==r[a+"1"] and r[a+"0"] not in (r["gold"],"INVALID")
    core=[r for r in rows if r["group"]=="main"]; ctx=[r for r in rows if r["group"]=="context"]
    assert len(core)==60 and len(ctx)==8
    def cells(rr):
        return {a:[sum(r[a+"0"]==r["gold"] for r in rr),sum(r[a+"1"]==r["gold"] for r in rr),
                   sum(robust(r,a) for r in rr)] for a in arms}
    sums={g:cells(rr) for g,rr in (("main",core),("context",ctx))}
    for g in sums:
        for a in arms[:3]:assert sums[g][a]==verified["counts"][g][a]
    pairs={a:sum(all(robust(r,a) for r in ctx if r["id"].startswith("p"+str(i))) for i in range(4)) for a in arms}
    family={k:{a:sum(robust(r,a) for r in core if r["gold"]==k) for a in arms} for k in manifest["menu"]}
    same={g:{a:[r["id"] for r in rr if repeat(r,a)] for a in arms} for g,rr in (("main",core),("context",ctx))}
    strict=[r["id"] for r in rows if repeat(r,"plain") and repeat(r,"examples") and r["plain0"]==r["examples0"]]
    by_id={r["id"]:r for r in rows}
    stable=[k for k in strict if by_id[k]["group"]=="main" and by_id[k]["gold"]!="ask" and repeat(by_id[k],"hybrid") and by_id[k]["hybrid0"]==by_id[k]["plain0"]]
    assert stable==verified["stable_candidates"]
    perf={}
    for arm in ("plain","examples"):
        rs=[r for i in range(2) for r in json.loads((out/f"pass{i}.json").read_bytes())["results"]
            if r["case"].endswith(":"+arm)]
        perf[arm]={}
        for field in ("ttft_ms","total_ms"):
            v=sorted(r[field] for r in rs)
            perf[arm][field]=[round(statistics.median(v),2),round(v[math.ceil(.95*len(v))-1],2)]
    counts=Counter()
    for r in core:
        counts[(robust(r,"plain"),robust(r,"examples"))]+=1
    summary=dict(scores=sums,families=family,all_four_same_wrong=strict,stable_eligible=stable,
                 repeats=same,pairs=pairs,p50_p95_ms=perf,paired_transitions={str(k):v for k,v in counts.items()},
                 wrapper_sha256=hashlib.sha256((root/"fresh_desktop_gate_20261104.py").read_bytes()).hexdigest())
    (out/"field-chart.json").write_text(json.dumps(summary,indent=2),encoding="utf8")
    def rend(r,a):return r[a+"0"]+" / "+r[a+"1"]
    lines=["# Fresh Windows commands: complete decision ledger", "",
        "One row per **request plus state**. The text is a researcher-written test input, not a transcript from the owner. Two labels in a cell mean normal / reversed menu order. The proposed action was never executed. Native shortcuts matched no utterance in this bank, so their output equals the examples column throughout. The prior source rule is replayed on synthetic source inventory; this is not a measure of source acquisition.","",
        "| ID | What the owner might say | State | Expected | Stock | Stock + examples | After source rule |",
        "|---|---|---|---|---|---|---|"]
    short={s:f"D{i}" for i,s in enumerate(states,1)}
    for r in rows:
        lines.append("| "+" | ".join([r["id"],r["text"],short[r["state"]],r["gold"],rend(r,"plain"),rend(r,"examples"),rend(r,"guard")])+" |")
    lines+=["","## Desktop-state key",""]+[f"- **{label}:** {s}" for s,label in short.items()]
    lines+=["","## Labels",""]+[f"- **{k}:** {v}" for k,v in manifest["menu"].items()]
    lines+=["","[Frozen prompts and states](manifest.json) · [Full generations and timings](decisions.csv) · [Derived chart data](field-chart.json)"]
    (out/"COMMAND_LEDGER.md").write_text("\n".join(lines)+"\n",encoding="utf8")
    print(json.dumps(summary))

if __name__=="__main__":main(Path(sys.argv[1]).resolve(strict=True))
