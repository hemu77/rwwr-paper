import csv
import json
import sys
from pathlib import Path
from binding_cases import ARMS, render

out=Path(sys.argv[1])
m=json.loads((out/"summary.json").read_text()); c=json.loads((out/"manifest.json").read_text())
with (out/"answers.csv").open(newline="") as f: rows=list(csv.DictReader(f))
assert len(rows)==len(c)==40 and m["accuracy"]["fresh"]["n"]==32
with (out/"exact_prompts.json").open("x",encoding="utf8") as f:
    json.dump({k:{a:render(v,a) for a in ARMS} for k,v in c.items()},f,indent=2)
s=["# Does an explicit binding help stock Qwen read the right cell?", "",
   "Same installed Qwen3-4B-Q4_K_M on an RTX 3050 Ti Laptop GPU; no weight edits or training. "
   "Three arms: untouched report/question; same prompt plus a semantic field, row and column hint with no numeric answer; "
   "same hint plus the value returned by deterministic lookup. The third tests grounded readback, not unassisted reasoning. "
   "The binder receives the rendered report, requested field, region and month, never the answer key.",
   "","| Set | Cases | Raw | Column hint | Resolved cell |","|---|---:|---:|---:|---:|"]
for k,d in m["accuracy"].items():
    if k!="legend": s.append(f'| {k} | {d["n"]} | {d["raw"]} | {d["column"]} | {d["cell"]} |')
s+=["",f'Historical wrong answers reproduced exactly: {m["previous_wrong_answers_reproduced"]}/8. '
     f'Completions differing between repeats: {m["differing_repeats"]}/120. Counts require a bare integer (whitespace ignored), '
     "end-of-generation, and correctness on both runs. The aggregate fresh row and its slices overlap.",
     "","## Failures, including those fixed by grounding","",
     "| Fixture | Expected | Raw | Column hint | Resolved cell |","|---|---:|---:|---:|---:|"]
for e in m["failed_rows"]:
    s.append("| "+" | ".join(str(e[k]).replace("|","\\|").replace("\n","<br>") for k in ("id","expected","raw","column","cell"))+" |")
s+=["","## Warm inference and rendering","",
    "| Arm | First token median | Full answer median | Median paired added time, full answer (IQR) | Render median | Median extra tokens |",
    "|---|---:|---:|---:|---:|---:|"]
for a,t in m["latency"].items():
    v=t["total_ms"];s.append(f'| {a} | {t["ttft_ms"]["median"]:.2f} ms | {v["median"]:.2f} ms | '
        f'{v["paired_delta"]:+.2f} ms ({v["p25_delta"]:+.2f} to {v["p75_delta"]:+.2f}) | {t["render_ms"]["median"]*1000:.1f} µs | '
        f'{t["tokens"]["paired_delta"]:+g} |')
s+=["","40 distinct questions: 8 selected prior failures plus both fields on 16 new reports in 4 layouts. "
     "240 scored calls. Same 24-layer Vulkan offload, no tracing, greedy decoding, KV cleared and one distinct warm-up per process. "
     "The first pass shuffled case order and cycled arm order; the second reversed the entire sequence. "
     "Latency includes constructing the binding, tokenization and inference. Per-case times are means of two passes; the added time is the median "
     "of within-question differences. IQR is the middle half of differences, not a confidence interval. "
     "Excludes loading the model, screen capture, OCR, and EDITH's UI. Sampled peak whole-GPU VRAM: "
     f'{max(v["peak_mib"] for v in m["vram"]):.0f} MiB.',
     "",f'Stock GGUF checksum verified before and after: `{m["verified_model_sha256"]}`. '
     "The schema reader only handles these synthetic report conventions. An ambiguous or unknown mapping must not authorize an action.",
     "","[All answers and paired timings](answers.csv) · [Exact model inputs](exact_prompts.json) · [Metrics](summary.json) · [Binder](../binding_cases.py) · [Runner](../binding_run.py)"]
(out/"REPORT.md").write_text("\n".join(s)+"\n",encoding="utf8")
