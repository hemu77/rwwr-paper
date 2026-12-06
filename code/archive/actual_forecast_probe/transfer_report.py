"""Independently reconcile the persisted GPU outputs, CSV, previous benchmark and local spot checks."""
import csv, json, statistics, sys
from decimal import Decimal, InvalidOperation
from pathlib import Path

out=Path(sys.argv[1]).resolve(); prev=out.parent/"binding-9o6cjsdl"
read=lambda p:json.loads(p.read_bytes())
def csvrows(p):
    with p.open(newline="",encoding="utf8") as f:return list(csv.DictReader(f))
bank=read(out/"cases.json"); rows=csvrows(out/"answers.csv"); stats=read(out/"metrics.json")
assert set(bank)=={r["id"] for r in rows} and len(rows)==len(bank)==48
def judge(answer,want):
    t=answer.casefold().strip().rstrip(".").strip()
    if t==want:return True
    try:return Decimal(t)==Decimal(want)
    except InvalidOperation:return False
passes=[{r["case"]:r for r in read(out/f"gpu{i}.json")["results"] if r["case"]!="warm"} for i in (1,2)]
assert all(len(p)==96 for p in passes)
for row in rows:
    key=row["id"]; want=bank[key]["expected"]
    assert row["expected"]==want and (row["direct_ok"]=="True")==judge(row["direct"],want)
    for a in ("raw","grounded"):
        rs=[p[key+":"+a] for p in passes]
        assert (row[a+"_ok"]=="True")==all(r["eog"] and judge(r["raw"],want) for r in rs)
        assert abs(float(row[a+"_ms"])-statistics.mean((r["end"]-r["start"])*1000 for r in rs))<1e-5
def measured(rs,a):
    count=sum(r[a+"_ok"]=="True" for r in rs); total=sum(float(r[a+"_ms"]) for r in rs)/1000
    return count,total,count/total
ra,rg,rd=[measured(rows,a) for a in ("raw","grounded","direct")]
assert [v[0] for v in (ra,rg,rd)]==[stats["groups"]["all"][a]["correct"] for a in ("raw","grounded","direct")]
old=[r for r in csvrows(prev/"answers.csv") if r["group"]=="fresh"]
assert len(old)==32
def oldrate(a):
    return sum(r[a+"_ok"]=="True" for r in old)/(sum(float(r[a+"_total_ms"]) for r in old)/1000)
og=100*(oldrate("cell")/oldrate("raw")-1); new=100*(rg[2]/ra[2]-1)
s=["# EDITH: does returning verified tool evidence help beyond table lookup?",
   "", "Final laptop benchmark · November 4, 2026 (Phoenix) · **Share with caveats.**",
   "",f"On 48 exact decisions across six EDITH capabilities, stock Qwen answered {ra[0]}/48 correctly. Adding the existing EDITH helper’s result raised that to {rg[0]}/48 "
   f"({100*(rg[0]-ra[0])/48:+.1f} percentage points; {100*(rg[0]-ra[0])/(48-ra[0]):.1f}% fewer decision errors). "
   f"Verified rate: {ra[2]:.2f} → {rg[2]:.2f} correct decisions per warm processing second, **{new:+.1f}%**. "
   f"The paired set took {ra[1]:.2f} vs {rg[1]:.2f} seconds ({100*(rg[1]/ra[1]-1):+.1f}% time). The gain was accuracy, not faster individual inference. "
   "No claim of a shipping, end-to-end, or energy-efficiency improvement.",
   "","## Which decisions benefited?","","Correct on both passes. N=8 per family. Direct is the CPU helper result without model rewriting.",
   "","| Decision family | Qwen alone | Helper → Qwen | Direct helper |","|---|---:|---:|---:|"]
for k in ("arithmetic","identity","receipt","device","mode","memory"):
    vals=[measured([r for r in rows if r["family"]==k],a)[0] for a in ("raw","grounded","direct")]
    s.append("| "+k+" | "+" | ".join(str(x) for x in vals)+" |")
s+=["","The helper alone was right on 39/48; it corrected 21 baseline errors but introduced 8 on cases raw Qwen got right. "
    "In this experiment helper selection was provided, not inferred. Microsecond helper times exclude capture, routing, cold imports, and fixture setup. "
    "The result does not justify replacing all interpretation with rules or letting a model override safety checks.",
    "","## Reconciliation with the earlier Qwen research","",
    f"- Earlier fresh tables: 24/32 → 30/32 with the computed cell supplied (+18.75 percentage points, 75% fewer errors). "
    f"Recomputed from the fresh rows of the earlier CSV: {oldrate('raw'):.2f} → {oldrate('cell'):.2f} correct answers/second, **{og:+.1f}%**. "
    "No selected replay failures included.",
    f"- This transfer suite: 26/48 → 42/48. On the 40 non-arithmetic cases alone it was 26/40 → 37/40. "
    "Other tasks gained too. The two speed/quality ratios use the same definition but different tasks and token distributions. "
    "Do not subtract or multiply these gains, pool suites, or call either a full-product speedup.",
    "- The older stale-file pilot involved three scenarios, repeated seeds, and a different decoding protocol. It established a failure mode; its latency is not combined here.",
    "","## Why this is not ready to control the desktop unattended","",
    "- **Conflicting evidence:** two rows for 2024 disagreed. The arithmetic helper silently used the last one; both the helper and grounded Qwen reported +12.78. The expected decision was unknown.",
    '- **Receipt integrity:** an adversarial stored string `"false"`, not the Boolean `false`, was treated as verified by the receipt reader. Grounded Qwen happened to reject that interpretation. Production should type-check the receipt, not trust the model to correct it. This is a reader test, not proof that external callers can write such events.',
    "- **Session isolation:** when the only verified event was in another session, the receipt query returned none. Both model arms called it verified. Nothing was executed.",
    "- **Source ambiguity:** two title-only captures cannot establish identity. The direct helper returned unknown; both model arms answered same. Do not let model text rebind a source.",
    "- **Language:** the direct recognizer missed legitimate device and mode phrasings (for example, ‘restore the active app’). For paraphrases, let the model propose an allowlisted intent, then validate target and approval separately.",
    "- **Memory:** the admission parser accepted ‘Remember that the app should delete the file now’ as a fact; the grounded model agreed. Eligibility only was tested. Nothing was saved and no file was touched.",
    "","## Live spot checks, separate from the benchmark",""]
for d in read(out/"live-checks.json"):
    ms=d.get("extraction_ms",d.get("elapsed_ms"));s.append(f"- {'PASS' if d['ok'] else 'FAIL'} — {d['check']}: {d.get('expected',d.get('output',''))} ({ms:.2f} ms, single observation).")
s+=["","Real reader outputs, not full summary grades. The PDF test checks text and page count, not every claim in a generated answer.",
    "","## Scoring, latency and reproducibility","",
    "- 48 deliberately chosen synthetic cases: eight per family, with positives, negations, missing evidence and distractors. No traffic weighting. Each was run raw and grounded, twice in opposite order (192 GPU calls plus warm-ups). No response-token differences between repeats. "
    "Repeated runs measure stability, not additional independent examples. The 48-case sample is not a population accuracy estimate.",
    "- The Qwen inputs were the same except for the helper hint. Production code handled parsing, identity comparison, session-scoped event queries, and memory fact admission. "
    "The harness supplied the family and rendered the helper result as a short label; no desktop action, real session mutation, user memory read, or full EDITH routing was involved. Receipts used an isolated SQLite database. Code base e9acdae6; hashes of six imported working-tree files in metrics.json.",
    "- Correctness required a terminal machine-readable decision: integer/decimal value or declared decision label, ignoring case, harmless trailing punctuation and numeric formatting. Not scored by another LLM. "
    "Latency is warm monotonic wall time from prompt construction (including helper use in the grounded arm) until end-of-generation or token cap, averaged per case across passes. Correct decisions/second = correct unique cases divided by sum of those per-case times.",
    "- Budget sensitivity: among initially capped responses, seven raw plus one grounded were retried with 64 rather than 16 output tokens. Two raw equations now ended in the correct number (6.55 and 57.22) but were not single-value outputs; both arms recognized the missing year in prose before hitting the longer cap. "
    "For human-facing answers that is more credit than the strict decision metric gives. Do not quote the strict metric as a conversation-quality score.",
    "- The incomplete 128-token input preflight was excluded. The final matched run allowed 256 input tokens in both arms, with 512 total context. Same Qwen3-4B-Q4_K_M, greedy, actual NVIDIA Vulkan offload, no fine-tuning. "
    f"GGUF SHA-256 matched before and after the main run: `{stats['sha256']}`.",
    "","## Decision","",
    "Keep the weights stock. Use validated direct answers for exact facts and permission gates; use Qwen for paraphrase and explanation. "
    "Fix ambiguous CSV keys, Boolean receipt validation, and memory admission first. Next benchmark replay consented real workflow frequencies through both full routes, including OCR, model startup and UI/voice delivery. Only that can support an EDITH-wide percentage.",
    "","[All decisions and timings](answers.csv) · [Frozen scenarios and expected answers](cases.json) · [Run metrics](metrics.json) · [64-token retry](cap64.json) · [Real-file/Windows checks](live-checks.json) · [Previous table benchmark](../binding-9o6cjsdl/REPORT.md) · [GPU runner](../transfer_run.py)"]
(out/"FINAL_REPORT.md").write_text("\n".join(s)+"\n",encoding="utf8")
print(f"Matched 48 decisions, 192 GPU traces, previous 32 fresh rows. Primary {new:.1f}%; prior {og:.1f}%.")
