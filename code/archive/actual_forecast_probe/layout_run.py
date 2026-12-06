import csv
from collections import Counter
import json
from pathlib import Path
import runpy
import statistics as stat
import subprocess
import sys
import tempfile
import time

import numpy as np
import probe
from layouts import FIELDS, LAYOUTS, PAIRS, cases, cid, design_check, order

ROOT = Path(__file__).resolve().parent
C = cases()
design_check(C)
IDS = order(C)
CONTROL = [cid("fields",0,0,"actual"),cid("legend",3,1,"forecast")]
def worker(mode, half, path):
    ids=IDS[:48] if half=="first" else IDS[48:]
    ids=(ids if mode=="off" else list(reversed(ids)))+["ctrl_"+k for k in CONTROL]
    def prompt(k):
        return probe.make_prompt("warm") if k=="warm" else C[k.removeprefix("ctrl_")]["prompt"]
    def score(k,s):
        return probe.score_answer("warm",s) if k=="warm" else s.strip()==C[k.removeprefix("ctrl_")]["expected"]
    probe.block(mode,ids,path,prompt_fn=prompt,score_fn=score)

def experiment():
    from hashlib import sha256
    legacy=runpy.run_path(str(ROOT.parent/"EDITH_REPORT_PILOT_2026-11-03.py"))
    assert legacy["MODEL"].resolve()==probe.MODEL.resolve() and legacy["sha"]()==probe.SHA
    out=Path(tempfile.mkdtemp(prefix="layouts-",dir=ROOT))
    print("Evidence:",out,flush=True)
    manifest=json.dumps(C,sort_keys=True,indent=2).encode()
    (out/"cases.json").write_bytes(manifest)
    meters=legacy["Sampler"]()
    meters.thread.start()
    runs={}; vec={}; idx={}; control={}; backends=set(); peaks={}
    try:
        for j,(mode,half) in enumerate([("off","first"),("on","last"),("on","first"),("off","last")]):
            stem=out/f"{j+1}-{mode}-{half}"
            idle,start=meters.read(),time.perf_counter()
            with stem.with_suffix(".log").open("xb") as log:
                proc=subprocess.run([sys.executable,"-B",__file__,"worker",mode,half,str(stem.with_suffix(".json"))],
                    stdout=log,stderr=log,timeout=180)
            if proc.returncode:
                raise RuntimeError(stem.with_suffix(".log").read_text(errors="replace")[-1600:])
            data=json.loads(stem.with_suffix(".json").read_text())
            peaks[stem.name]=dict(idle_mib=idle,**meters.stats(start,time.perf_counter()))
            for r in data["results"][1:]:
                k=r["case"]
                if k.startswith("ctrl_"): continue
                assert (k,mode) not in runs
                runs[k,mode]=r
            if mode=="on":
                with np.load(stem.with_suffix(".npz"),allow_pickle=False) as z:
                    for r in data["results"][1:]:
                        k=r["case"]
                        for l in probe.LAYERS:
                            key=f"{k}_L{l}"; meta=data["tensors"][key]
                            assert meta["row"]==len(r["tokens"])-1 and meta["shape"]==[probe.WIDTH,len(r["tokens"]),1,1]
                            backends.add(meta["backend"])
                            if k.startswith("ctrl_"):
                                control.setdefault((k[5:],l),[]).append(z[key])
                            else: vec[k,l]=z[key]
            print(f"{stem.name}: 48 scored",flush=True)
    finally:
        meters.close()
        with (out/"gpu.csv").open("x",newline="") as f:
            w=csv.writer(f);w.writerow(("perf_counter_s","gpu_used_MiB"));w.writerows(meters.samples)
    assert legacy["sha"]()==probe.SHA and len(runs)==2*len(C) and backends=={"Vulkan0"}
    repeat=max(probe.compare_vectors(vec[k,l],v)["max_abs"] for (k,l),vs in control.items() for v in vs)
    disagreements=[k for k in C if any(runs[k,"off"][f]!=runs[k,"on"][f] for f in ("tokens","completion_tokens","eog"))]
    rows=[]
    def contrast(kind,x,y):
        a,b=runs[x,"on"]["tokens"],runs[y,"on"]["tokens"]
        assert a!=b and a[-1]==b[-1]
        comparable=len(a)==len(b)
        row=dict(kind=kind,layout=C[x]["layout"],x=x,y=y,aligned=comparable)
        if comparable:
            d={l:probe.compare_vectors(vec[x,l],vec[y,l])["relative_l2"] for l in probe.LAYERS}
            ordered=sorted(d,key=d.get,reverse=True)
            row.update({f"L{l}":v for l,v in d.items()})
            row["winner"]=ordered[0] if d[ordered[0]]>d[ordered[1]]+1e-9 else "tie"
        rows.append(row)
    for layout in LAYOUTS:
        for i in range(len(PAIRS)):
            for field in FIELDS: contrast("labels",cid(layout,i,0,field),cid(layout,i,1,field))
            for s in (0,1): contrast("question",cid(layout,i,s,"actual"),cid(layout,i,s,"forecast"))
    def group(sub):
        ok=[r for r in sub if r["aligned"]]
        return dict(eligible=len(ok),all=len(sub),wins=dict(Counter(r["winner"] for r in ok)),
                    medians={l:stat.median(r[f"L{l}"] for r in ok) for l in probe.LAYERS} if ok else {})
    mistakes=[]; layouts={}
    for layout in LAYOUTS:
        keys=[k for k in C if C[k]["layout"]==layout]
        for k in keys:
            r=runs[k,"off"]
            if not r["correct"]: mistakes.append(dict(id=k,expected=C[k]["expected"],raw=r["raw"],eog=r["eog"]))
        layouts[layout]=dict(correct=sum(runs[k,"off"]["correct"] for k in keys),n=len(keys),
            labels=group([r for r in rows if r["kind"]=="labels" and r["layout"]==layout]),
            question=group([r for r in rows if r["kind"]=="question" and r["layout"]==layout]))
    per_field={f:sum(runs[k,"off"]["correct"] for k in C if C[k]["field"]==f) for f in FIELDS}
    timings={m:dict(ttft_ms=stat.median(runs[k,m]["ttft_ms"] for k in C),
                     total_ms=stat.median(runs[k,m]["total_ms"] for k in C),
                     peak_mib=max(v["peak_mib"] for n,v in peaks.items() if f"-{m}-" in n)) for m in ("off","on")}
    summary=dict(layouts=layouts,per_field=per_field,mistakes=mistakes,trace_disagreements=disagreements,
        repeat_max_abs=repeat,timings=timings,blocks=peaks,
        groups={kind:group([r for r in rows if r["kind"]==kind]) for kind in ("labels","question")},
        manifest_sha256=sha256(manifest).hexdigest(),model_sha256_verified_before_after=probe.SHA,backends=sorted(backends))
    (out/"metrics.json").write_text(json.dumps(summary,indent=2))
    with (out/"contrasts.csv").open("x",newline="") as f:
        w=csv.DictWriter(f,fieldnames=["kind","layout","x","y","aligned","L13","L24","L34","winner"]);w.writeheader();w.writerows(rows)
    with (out/"answers.csv").open("x",newline="",encoding="utf8") as f:
        w=csv.writer(f);w.writerow(["case","expected","stock_answer","stock_correct","traced_answer","eog"])
        for k in C: w.writerow([k,C[k]["expected"],runs[k,"off"]["raw"],runs[k,"off"]["correct"],runs[k,"on"]["raw"],runs[k,"off"]["eog"]])
    print(json.dumps({k:v for k,v in summary.items() if k not in ("layouts","blocks")},indent=1))

if __name__=="__main__":
    if sys.argv[1:2]==["worker"]: worker(sys.argv[2],sys.argv[3],Path(sys.argv[4]))
    else: experiment()
