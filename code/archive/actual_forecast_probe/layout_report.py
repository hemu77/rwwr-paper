"""Check ground truth against the rendered reports, then publish the recorded results."""
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

def read_field(c):
    l,f,s=c["layout"],c["field"],c["report"]
    lines=s.splitlines()
    if l=="two_panes": s=s.split("RIGHT PANE")[0]
    if l=="revisions": s=s.split("Superseded")[0]
    if l in ("fields","two_panes","revisions"):
        return re.search(r"\b"+f+r"\s*[:=]\s*(\d+)",s)[1]
    if l=="transposed":
        row=next(line for line in lines if line.startswith(f+" |"))
        return row.split(" | ")[lines[1].split(" | ").index("North")]
    if l=="legend": f=re.search(r"\b([XY]) = "+f+r"\b",s)[1]
    return next(line for line in lines if line.startswith("North |")).split(" | ")[lines[1].split(" | ").index(f)]

def report(out):
    c=json.loads((out/"cases.json").read_text())
    with (out/"answers.csv").open(newline="",encoding="utf8") as f: answers=list(csv.DictReader(f))
    m=json.loads((out/"metrics.json").read_text())
    assert {a["case"] for a in answers}==set(c) and len(answers)==len(c)
    assert all(read_field(c[a["case"]])==a["expected"]==c[a["case"]]["expected"] for a in answers)
    missed=[a for a in answers if not (a["stock_answer"].strip()==a["expected"] and a["eog"]=="True")]
    assert {a["case"] for a in missed}=={e["id"] for e in m["mistakes"]}
    s=["# Stock Qwen: actual vs forecast across report layouts","",
       f"Stock exact answers: **{len(answers)-len(missed)}/{len(answers)}**. Ground truth was also decoded independently from all 96 rendered reports. "
       "The 96 prompts cross 6 layouts, 4 fixed pairs of new values, 2 label assignments and 2 requested fields. They are not 96 independent reports. "
       "The same prompts ran with and without tracing; duplicates and warmups do not enter the accuracy denominator.","",
       "| Layout | Actual / 8 | Forecast / 8 | Block 24 leads: labels swapped | Block 24 leads: question switched |",
       "|---|---:|---:|---:|---:|"]
    for name,d in m["layouts"].items():
        n=Counter(c[a["case"]]["field"] for a in answers if c[a["case"]]["layout"]==name and a["stock_correct"]=="True")
        fmt=lambda k:f'{d[k]["wins"].get("24",0)}/{d[k]["eligible"]}'
        s.append(f'| {name} | {n["actual"]} | {n["forecast"]} | {fmt("labels")} | {fmt("question")} |')
    s+=["","## Failed stock answers",""]
    for a in missed:
        s.append(f'- `{a["case"]}`: expected **{a["expected"]}**, returned {json.dumps(a["stock_answer"])}; end-of-generation={a["eog"]}.')
    if not missed: s.append("None on this suite.")
    s+=["","## Activation comparisons","",
        "Read-only prefill: identical final prompt token before the first answer digit; same-position pairs only. "
        "Three 2,560-element residual-stream outputs on Vulkan0. Distance = L2 difference divided by mean vector norm. "
        "Win means largest distance among blocks 13, 24 and 34, not causal responsibility.","",
        "| Contrast | Aligned / total | Block 13 median | Block 24 median | Block 34 median | Winners (count) |",
        "|---|---:|---:|---:|---:|---|"]
    for k,d in m["groups"].items():
        cols=" | ".join(f'{100*d["medians"][l]:.2f}%' for l in ("13","24","34"))
        s.append(f'| {k} | {d["eligible"]}/{d["all"]} | {cols} | {d["wins"]} |')
    s+=["",f'Two identical-prompt control cases across traced blocks: max absolute vector difference vs original = {m["repeat_max_abs"]}. '
          f'Tracing changed output/input token sequences or end status in {len(m["trace_disagreements"])} of 96 comparisons.',
          "","## Runtime","","| Mode | Median first token | Median complete | Sampled peak VRAM |","|---|---:|---:|---:|"]
    for k,v in m["timings"].items():
        s.append(f'| {k} | {v["ttft_ms"]:.1f} ms | {v["total_ms"]:.1f} ms | {v["peak_mib"]:.1f} MiB |')
    s+=["","RTX 3050 Ti Laptop GPU, llama.cpp 10326, 24 GPU layers requested, 512-token context, stock Qwen3-4B-Q4_K_M. "
          "Greedy, unconstrained decoding (16-token cap); cleared KV between prompts. Counterbalanced block order: off/on/on/off. "
          "Warm inference only. NVML samples approximate whole-device usage at 50 ms intervals, not per-process allocation.",
          "",f'Stock GGUF SHA-256 verified before and after: `{m["model_sha256_verified_before_after"]}`. '
          f'Fixture manifest hash: `{m["manifest_sha256"]}`.',
          "","No training, interventions, edits to the weights, or live desktop actions. A synthetic text test is not a computer-use safety evaluation.",
          "","[Every answer](answers.csv) · [Every contrast](contrasts.csv) · [Full prompts](cases.json) · [Metrics](metrics.json) · [Telemetry](gpu.csv)"]
    (out/"REPORT.md").write_text("\n".join(s)+"\n",encoding="utf8")
    print("\n".join(s[:13]))

if __name__=="__main__": report(Path(sys.argv[1]))
