"""Re-score raw replies and time only paired, identical completions. Run next to downloaded archives."""
import collections
import hashlib
import json
import statistics as st
from pathlib import Path

R=Path(__file__).resolve().parent
def load(name):return json.loads((R/name).read_bytes())
def ratio(a,b):return st.median(a[x]["ns"]/b[x]["ns"] for x in a if a[x]["text"]==b[x]["text"] and a[x]["n"]==b[x]["n"] and a[x]["finish"]==b[x]["finish"]=="stop" and min(a[x]["ns"],b[x]["ns"],a[x]["n"])>0)
def score():
    p=load("EDITH_LAYER_ABLATION_RESULTS_20261106.json")
    assert not p["complete.json"]["gpu_after"] and p["stock.json"]["artifact"]["sha256"]==p["complete.json"]["source_after"]
    for n,h in p["complete.json"]["files"].items():assert hashlib.sha256(json.dumps(p[n],indent=2).encode()).hexdigest()==h,n
    gold={r['id']:r['answer'] for r in p['cases.json']}
    summary={"n_unique_prompts":len({r['q'] for r in p['cases.json']}),"pilot":{},"timing":[]}
    for arm in ("stock","cut31","cut24"):
        v=p[arm+".json"];rows=v["results"]
        assert len(rows)==len(gold)==28 and {x["id"] for x in rows}==gold.keys()
        for x in rows: assert x["correct"]==(x["text"].strip()==gold[x["id"]] and x["finish"]=="stop")
        summary["pilot"][arm]=dict(score=sum(x["correct"] for x in rows),misses=[x["id"] for x in rows if not x["correct"]],bytes=v["artifact"]["bytes"],gpu=v["gpu"],median_ms=st.median(x["ms"] for x in rows))
    data=load("EDITH_LAYER_TIMING_20261106.json"); run=data['timing']
    assert run["gpu_after"]=="" and len(run["rows"])==256
    assert hashlib.sha256(json.dumps(run,indent=2).encode()).hexdigest()==data['timing_sha256']
    for k in range(4):
        arms=[{x['id']:x for x in run["rows"] if x["block"]==k and x["arm"]==arm} for arm in ("stock","cut31")]
        a,b=arms
        assert len(a)==len(b)==32 and a.keys()==b.keys()
        for i in a:assert a[i]["expected"]==b[i]["expected"] and (i.startswith("copy-") or a[i]["expected"]==gold[i])
        row={"order":run['arms'][k]}
        for family in ("short","copy"):
            aa={i:x for i,x in a.items() if i.startswith('copy-')==(family=='copy')}; bb={i:b[i] for i in aa}
            match=[i for i in aa if aa[i]["text"]==bb[i]["text"] and aa[i]["n"]==bb[i]["n"] and aa[i]["finish"]==bb[i]["finish"]=="stop"]
            row[family]={"matched":len(match),"n":len(aa),"median_decode_ratio":ratio(aa,bb) if match else None,
                         "median_paired_wall_ratio":st.median(aa[i]["ms"]/bb[i]["ms"] for i in match) if match else None,
                         "correct":[sum(r["text"].strip()==r["expected"] and r["finish"]=="stop" for r in t.values()) for t in (aa,bb)]}
        summary["timing"].append(row)
    return summary
if __name__=="__main__": print(json.dumps(score(),indent=2))
