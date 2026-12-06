"""Counterbalanced GPU experiment. Each worker owns and frees its own context."""
import csv
import json
from pathlib import Path
import runpy
import statistics
import subprocess
import sys
import tempfile
import time

import numpy as np
from probe import LAYERS, MODEL, SHA, compare_vectors

root = Path(__file__).resolve().parent
legacy = runpy.run_path(str(root.parent / "EDITH_REPORT_PILOT_2026-11-03.py"))
assert legacy["MODEL"].resolve() == MODEL.resolve() and legacy["sha"]() == SHA
out = Path(tempfile.mkdtemp(prefix="run-", dir=root))
print("Evidence:", out, flush=True)
sampler = legacy["Sampler"]()
sampler.thread.start()
blocks, trials, captured = [], [], []
try:
    for index,(mode,order) in enumerate([("off","AB"),("on","BA"),("on","AB"),("off","BA")],1):
        stem = out / f"{index}-{mode}-{order}"
        idle,start = sampler.read(),time.perf_counter()
        with stem.with_suffix(".log").open("xb") as log:
            proc = subprocess.run([sys.executable,"-B",str(root/"probe.py"), mode, order,
                                   str(stem.with_suffix(".json"))],stdout=log,stderr=log,timeout=150)
        if proc.returncode:
            print(stem.with_suffix(".log").read_text(encoding="utf8",errors="replace")[-3200:])
            raise SystemExit(f"worker failed: {proc.returncode}")
        data = json.loads(stem.with_suffix(".json").read_text())
        block = dict(index=index,mode=mode,order=order,idle_mib=idle,
                     session=sampler.stats(start,time.perf_counter()))
        blocks.append(block)
        for r in data["results"][1:]:
            trials.append(dict(**r,mode=mode,index=index,vram=sampler.stats(r["start"],r["end"])))
        if mode=="on":
            captured.append((stem,data))
        print(stem.name, [(r["case"],r["raw"],round(r["total_ms"])) for r in data["results"][1:]],flush=True)
finally:
    sampler.close()
    with (out/"gpu.csv").open("x",newline="") as f:
        w=csv.writer(f);w.writerow(["perf_counter_s","gpu_used_MiB"]);w.writerows(sampler.samples)
assert legacy["sha"]()==SHA
bycase = {case:[r for r in trials if r["case"]==case] for case in "AB"}
assert all(len({tuple(r["tokens"]) for r in rr})==1 for rr in bycase.values())
a,b = [rr[0]["tokens"] for rr in bycase.values()]
assert len(a)==len(b) and a[-1]==b[-1] and a!=b
assert all(t["vram"]["samples"] for t in trials)
layers={}
with np.load(captured[0][0].with_suffix(".npz"),allow_pickle=False) as first, np.load(captured[1][0].with_suffix(".npz"),allow_pickle=False) as second:
    for l in LAYERS:
        ka,kb=f"A_L{l}",f"B_L{l}"
        meta=captured[0][1]["tensors"][ka]
        assert all(d["tensors"][key]==meta for _,d in captured for key in (ka,kb))
        layers[l]=dict(tensor=meta,swap=compare_vectors(first[ka],first[kb]),
                       swap_repeat=compare_vectors(second[ka],second[kb]),
                       repeat_A=compare_vectors(first[ka],second[ka]),repeat_B=compare_vectors(first[kb],second[kb]))
performance={}
for mode in ("off","on"):
    rr=[r for r in trials if r["mode"]==mode]
    performance[mode]=dict(ttft_median_ms=statistics.median(r["ttft_ms"] for r in rr),
        total_median_ms=statistics.median(r["total_ms"] for r in rr),n=len(rr),
        scoring_peak_mib=max(r["vram"]["peak_mib"] for r in rr),
        whole_worker_peak_mib=max(b["session"]["peak_mib"] for b in blocks if b["mode"]==mode))
summary=dict(model_sha256_verified_before_and_after=SHA,blocks=blocks,layers=layers,performance=performance,
             trials=trials,prompt_length=len(a),last_token=a[-1],changed_prompt_positions=[i for i,(x,y) in enumerate(zip(a,b)) if x!=y],
             correct=sum(r["correct"] for r in trials),tokens_identical_across_modes_and_repetitions=
             all(len({(tuple(r["completion_tokens"]),r["eog"]) for r in rr})==1 for rr in bycase.values()))
(out/"summary.json").write_text(json.dumps(summary,indent=2),encoding="utf8")
print(json.dumps({k:v for k,v in summary.items() if k not in ("trials","blocks")},indent=1))
