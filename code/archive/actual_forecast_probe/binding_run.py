"""Warm paired experiment. Rendering the binding is inside the measured inference clock."""
import csv
import hashlib
import itertools
import json
import random
import runpy
import statistics as st
import subprocess
import sys
import tempfile
import time
from pathlib import Path
import numpy as np
import probe
from binding_cases import ARMS, PRIOR, bind, fixtures, render

ROOT=Path(__file__).resolve().parent
def check(c):
    assert len(c)==40 and sum(v["group"]=="fresh" for v in c.values())==32
    older=json.loads((PRIOR/"cases.json").read_text())
    for k,v in c.items():
        if k in older: assert render(v,"raw")==older[k]["prompt"]
        note=bind(v["report"],v["field"],v["region"],v["month"],False)
        assert not any(str(x) in note for x in range(200,1000))
        receipt=bind(v["report"],v["field"],v["region"],v["month"],True)
        assert receipt==note+" Cell: "+v["expected"]+"."
        assert render(v,"column").replace("\nBinding: "+note,"")==render(v,"raw")
    bad="June closed tickets. Legend: X=actual; Y=forecast.\nregion|Y|X\nNorth|369|387"
    for s,m in [(bad+"\nNorth|667|332","June"),(bad.replace("Y=forecast","X=forecast"),"June"),(bad,"May")]:
        try: bind(s,"actual","North",m,True)
        except ValueError: pass
        else: raise AssertionError("ambiguous/missing target accepted")

def schedule(c):
    keys=list(c);random.Random(338718).shuffle(keys)
    perms=list(itertools.permutations(ARMS))
    return [k+":"+a for i,k in enumerate(keys) for a in perms[i%len(perms)]]

def worker(out,num):
    c=json.loads((out/"manifest.json").read_bytes()); ids=schedule(c)
    cost={}
    def prompt(tag):
        if tag=="warm": return probe.make_prompt("warm")
        k,a=tag.split(":")
        start=time.perf_counter_ns(); s=render(c[k],a); cost[tag]=(time.perf_counter_ns()-start)/1e6
        return s
    def score(tag,s):
        return probe.score_answer("warm",s) if tag=="warm" else s.strip()==c[tag.split(":")[0]]["expected"]
    probe.block("off",ids if num==1 else ids[::-1],out/f"pass{num}.json",prompt_fn=prompt,score_fn=score)
    (out/f"render{num}.json").write_text(json.dumps(cost))

def summary(out,manifest,peaks,manifest_sha):
    cells={}; repeats=0
    for i in (1,2):
        cost=json.loads((out/f"render{i}.json").read_text())
        for r in json.loads((out/f"pass{i}.json").read_text())["results"][1:]:
            k,a=r["case"].split(":"); r["render_ms"]=cost[r["case"]]
            cells.setdefault((k,a),[]).append(r)
    rows=[]; agg={}; tm={}
    for k,c in manifest.items():
        row={f:c[f] for f in ("group","layout","field","expected")};row["id"]=k
        for a in ARMS:
            r,s=cells[k,a];row[a]=r["raw"];row[a+"_repeat"]=s["raw"]
            repeats+=int((r["completion_tokens"],r["eog"])!=(s["completion_tokens"],s["eog"]))
            row[a+"_ok"]=r["correct"] and s["correct"]
            for f in ("ttft_ms","total_ms","render_ms"): row[a+"_"+f]=st.mean([r[f],s[f]])
            row[a+"_tokens"]=len(r["tokens"])
        rows.append(row)
    for label in ("replay","fresh","actual_fresh","forecast_fresh",*dict.fromkeys(r["layout"] for r in rows)):
        group=[r for r in rows if r["group"]==label or r["layout"]==label or r["field"]+"_"+r["group"]==label]
        agg[label]=dict(n=len(group),**{a:sum(r[a+"_ok"] for r in group) for a in ARMS})
    for a in ARMS:
        tm[a]={}
        for f in ("ttft_ms","total_ms","render_ms","tokens"):
            v=[r[a+"_"+f] for r in rows]; delta=[x-r["raw_"+f] for x,r in zip(v,rows)]
            tm[a][f]=dict(median=st.median(v),paired_delta=st.median(delta),
                          p25_delta=float(np.percentile(delta,25)),p75_delta=float(np.percentile(delta,75)))
    mistakes=[{key:r[key] for key in ("id","expected","raw","column","cell")} for r in rows if not all(r[a+"_ok"] for a in ARMS)]
    recovered={a:dict(fixed=sum(not r["raw_ok"] and r[a+"_ok"] for r in rows),
                      regressed=sum(r["raw_ok"] and not r[a+"_ok"] for r in rows)) for a in ARMS[1:]}
    old_reproduced=sum(r["raw"]==manifest[r["id"]]["old_wrong"] and r["raw_repeat"]==r["raw"] for r in rows if r["group"]=="replay")
    result=dict(accuracy=agg,latency=tm,changes=recovered,failed_rows=mistakes,previous_wrong_answers_reproduced=old_reproduced,
                differing_repeats=repeats,vram=peaks,verified_model_sha256=probe.SHA,manifest_sha256=manifest_sha)
    with (out/"answers.csv").open("x",newline="",encoding="utf8") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
    (out/"summary.json").write_text(json.dumps(result,indent=2))
    print(json.dumps({k:v for k,v in result.items() if k!="failed_rows"},indent=1),flush=True)

def run():
    c=fixtures();check(c); legacy=runpy.run_path(str(ROOT.parent/"EDITH_REPORT_PILOT_2026-11-03.py"))
    assert legacy["MODEL"].resolve()==probe.MODEL.resolve() and legacy["sha"]()==probe.SHA
    out=Path(tempfile.mkdtemp(prefix="binding-",dir=ROOT)); print("Evidence:",out,flush=True)
    manifest=json.dumps(c,indent=2).encode(); (out/"manifest.json").write_bytes(manifest)
    manifest_sha=hashlib.sha256(manifest).hexdigest()
    meter=legacy["Sampler"]();meter.thread.start();peaks=[]
    try:
        for i in (1,2):
            start=time.perf_counter()
            with (out/f"pass{i}.log").open("xb") as log:
                p=subprocess.run([sys.executable,"-B",__file__,"worker",str(out),str(i)],stdout=log,stderr=log,timeout=200)
            if p.returncode: raise RuntimeError((out/f"pass{i}.log").read_text(errors="replace")[-1900:])
            peaks.append(meter.stats(start,time.perf_counter()));print(f"Pass {i}: 120 scored",flush=True)
    finally:
        meter.close()
    assert legacy["sha"]()==probe.SHA and hashlib.sha256((out/"manifest.json").read_bytes()).hexdigest()==manifest_sha
    summary(out,c,peaks,manifest_sha)

if __name__=="__main__":
    if sys.argv[1:2]==["worker"]: worker(Path(sys.argv[2]),int(sys.argv[3]))
    else: run()
