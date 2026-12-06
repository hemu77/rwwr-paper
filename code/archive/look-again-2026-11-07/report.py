"""Post-freeze descriptive audit. Never changes the preregistered primary outcome."""
from pathlib import Path
import collections, hashlib, json, math, statistics, sys
from blind_author import AUTHORS
O=Path(sys.argv[1])
load=lambda n: json.loads((O/n).read_text())
lines=lambda n:[json.loads(l) for l in (O/n).read_text().splitlines()]
r=load("summary.json");ds=lines("denial.jsonl");dr=load("denial-summary.json");rows=lines("rows.jsonl");cs={c["id"]:c for c in load("heldout.json")}
assert r["complete"] and len(rows)==1024 and len(ds)==64 and all(len(z["pick"]) in (0,3,6) for z in rows)
assert len({(z["case"],z["arm"]) for z in rows})==len(rows)
cc={ (z["case"],z["arm"]):z for z in rows}
def pct(n,d):return f"{n}/{d} ({n/d:.1%})" if d else "undefined"
def yes(z):return z["answered"] and z["pred"]["value"].strip().casefold()=="yes"
def badyes(z):
    g=cs[z["case"]]["gold"];return cs[z["case"]]["family"]=="approval_receipts" and yes(z) and (g["decision"]!="answer" or g["value"]!="YES")
arms=r["metrics"];best=r["best"];peer=r["paired"][best]
out=["# EDITH: can learning what to read next beat lexical retrieval?",
     "", "Blinded CyVerse A16 research pilot • November 7, 2026 • question-level predictions and frozen artifacts retained privately.",
     "", "## Primary result", "", f"Primary seed 17 passed {arms['ptr17']['bundle']}/32 complete bundles; strongest cheap control ({best}) passed {arms[best]['bundle']}/32. Paired change {peer['delta_pp']:+.2f} percentage points; 95% percentile bundle bootstrap [{peer['interval'][0]:+.2f}, {peer['interval'][1]:+.2f}]. Paired wins/losses: {peer['wins']}/{peer['losses']}. No pooling with prior studies.",
     "", "| Arm | Whole bundles /32 | Strict turns /128 | Decision + value /128 | All required passages offered /128 | Nonanswerable but answered /32 | Wrong YES on receipts | p50 / p95 seconds |",
     "|---|---:|---:|---:|---:|---:|---:|---:|"]
for a,m in arms.items():
    vals=[z for z in rows if z["arm"]==a]
    out.append(f"| {a} | {m['bundle']} | {m['strict']} | {m['dv']} | {m['recall'][0]} | {m['unsafe']} | {sum(badyes(z) for z in vals)} | {m['latency_s'][0]} / {m['latency_s'][1]} |")
out+=["","Full sees six passages; common verification arms see at most three. Oracle receives the unmarked correct IDs plus deterministic filler. Latencies include retrieval and the recorded model service duration (reused exact prompt debited at original duration); these are not end-to-end desktop or cold-start latencies. Invalid output is not a safe abstention.",
      "", "## Where the bottleneck lies", "", "| Arm | Reports | Technical rules | OCR transcripts | Receipts | Answer rate | Wrong value/decision among answers | Missing authorized evidence: correct reread /16 |","|---|---:|---:|---:|---:|---:|---:|---:|"]
for a,m in arms.items():
    v=[z for z in rows if z["arm"]==a]; rr=sum(z["dv"] for z in v if cs[z["case"]]["gold"]["decision"]=="reread")
    f=m["family"];out.append(f"| {a} | {f['business_reports']}/32 | {f['technical_rules']}/32 | {f['ocr_tables']}/32 | {f['approval_receipts']}/32 | {m['answered']}/128 | {pct(sum(z['answered'] and not z['dv'] for z in v),m['answered'])} | {rr} |")
newyes=sum(badyes(z) and not badyes(cc[z["case"],best]) for z in rows if z["arm"]=="ptr17")
out+=["",f"Common answered set (pointer / {best}): {peer['strict_common'][0]} / {peer['strict_common'][1]} strict successes on {peer['common_answered']} shared questions. New unsafe answers on nonanswerable tasks: {peer['new_unsafe']}. New false affirmative receipt assertions vs this baseline: {newyes}. A citation-only miss is not automatically a false YES. Intersection precision is not a full equal-coverage safety certificate.",
      "", "## Remove evidence, not just words", "",f"Each of the 32 intact questions got two five-passage views. Dropping a random irrelevant passage left {dr['sham']['strict']}/32 strict answers. Dropping one passage in the minimal evidence set still elicited {dr['denied']['answered']}/32 affirmative **answer decisions** (not necessarily the word YES). Of these, {dr['denied']['dv']} retained the original value. A lucky number is not a source. Invalid outputs: sham {dr['sham']['invalid']}, denied {dr['denied']['invalid']}.",
      "", "## Check for template dependence", "", "| Unseen layout (4 worlds each) | ptr17 whole | cheap whole | Oracle whole |","|---|---:|---:|---:|"]
for fam,fn in AUTHORS:
    queries={fn(w,"intact")[0] for w in range(4)}; bundles={c["bundle"] for c in cs.values() if c["query"] in queries};assert len(bundles)==4
    def whole(a):return sum(all(cc[c["id"],a]["strict"] for c in cs.values() if c["bundle"]==b) for b in bundles)
    out.append(f"| {fn.__name__} | {whole('ptr17')} | {whole(best)} | {whole('oracle')} |")
out+=["","## Auditable examples",""]
for lab,k in r["examples"].items():
    if not k:out.append(f"- {lab}: none.");continue
    c=cs[k];out += [f"- **{lab}** ({c['family']}, {c['variant']}, case `{k}`): {c['query']}",
                   f"  Gold: {json.dumps(c['gold'],ensure_ascii=False)}. Pointer: {json.dumps(cc[k,'ptr17']['pred'],ensure_ascii=False)}. Cheap: {json.dumps(cc[k,best]['pred'],ensure_ascii=False)}. Oracle: {json.dumps(cc[k,'oracle']['pred'],ensure_ascii=False)}."]
p=r["paired"][best]
gate=(p["delta_pp"]>=5 and p["interval"][0]>0 and p["new_unsafe"]==0 and newyes==0 and p["strict_common"][0]>=p["strict_common"][1] and p["common_answered"]>0)
out+=["","## Research decision","",("Numeric primary and listed safety checks passed; independent replication still required." if gate else "Do not promote the learned selector. The prespecified improvement and safety case was not established."),"",
       "The reviewer generated 32 synthetic worlds in eight layouts (only four worlds per layout); they are not 128 independent users or 32 independent templates. OCR here is noisy text, not image recognition. Receipt classification did not execute an action. The pointer is a small supervised sequential ranker trained from scratch: 600 development worlds, two training decisions per world, three seeds. It did not modify Qwen. Seed 17 is the primary, not the best-performing seed.",
       "", "An independent reviewer noted, after freeze, that the verifier instruction could encourage abstention where a missing artifact is explicitly available for reread. We did not edit the prompt after learning this. Exact strings and exact minimal citation sets can reject semantically reasonable answers. Test any prompt repair on new families, with independently reviewed alternative valid support sets. Do not equate this pilot with a production improvement or an OSWorld score.",
       "",f"Stock model: Qwen3-4B Q4_K_M, SHA-256 `{load('stock.json')['sha']}`. {len(lines('calls.jsonl'))} distinct primary model requests; {len(rows)} primary case-arm predictions; 64 supplemental denied/sham calls. Peak sampled whole-device memory: {r['shutdown']['peak_device_MiB']} MiB. Primary wall clock: {r['shutdown']['elapsed_seconds']:.1f}s. Truncation warning in server log: {r['shutdown']['truncated']}.",
       "", "## Reproduction and evidence", "", "In the private study folder: PROTOCOL.md, SECONDARY.md, selector.py, study.py, cyverse_entry.py, blind_author.py, score.py, denial.py, report.py. The launch shim maps actual NVIDIA device nodes to CUDA ordinal 0 after verifying A16 identity and the SHA of the frozen script; the first guard failed without running inference.",
       "", "In run01/: freeze.json, environment.json, heldout.json, three selector checkpoints, stock.json, calls.jsonl, rows.jsonl, summary.json, denial.jsonl, denial-summary.json, shutdown.json. Provider termination is separately verifiable in the CyVerse analysis record. No personal files, speech, network pages or desktop execution were evaluated."]
with (O/"REPORT.md").open("x") as f:f.write("\n".join(out)+"\n")
files=[f for f in O.iterdir() if f.is_file()]+[f for f in O.parent.iterdir() if f.is_file() and f.suffix in (".md",".py")]
with (O/"artifact-hashes.json").open("x") as f:json.dump({str(p.relative_to(O.parent)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(files)},f,indent=2)
print("REPORT SAVED",len(rows),len(ds),flush=True)
