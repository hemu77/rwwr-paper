"""Score only the two leading, explicitly attributed answers; keep prose for review."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sqlite3
from statistics import median

HERE = Path(__file__).resolve().parent


def lead_pair(answer, field):
    s = answer.replace("**", "").replace("\u202f", "")
    s = re.sub(r"(?<=\d),(?=\d{3}\b)", "", s)
    tag = re.compile(r"\[S([12])\]", re.I)
    tags = list(tag.finditer(s))
    if len(tags) < 2 or tags[0][1] == tags[1][1] or s[:tags[0].start()].strip(" \n:-*"):
        return
    pair = {}
    for pos, match in enumerate(tags[:2]):
        value = s[match.end():tags[pos+1].start() if pos+1 < len(tags) else len(s)].strip()
        line = value.splitlines()[0].strip() if value else ""
        m = re.fullmatch(rf"[\s:*\-=•]*(?:(?:value|{field}(?: count)?)\s*[:=\-]\s*)?"
                         r"(\d{4}|unknown)\s*[.;,]?", line, re.I)
        if m is None:
            return
        pair[match[1]] = m[1].lower()
    return [pair["1"], pair["2"]]


def load(roots):
    rows, meta = {}, {}
    for root in roots:
        assert root.is_dir()
        data = [json.loads(s) for s in (root/"records.jsonl").read_text(encoding="utf8").splitlines()]
        cases = {c["index"]:c for c in json.loads((root/"cases.json").read_text(encoding="utf8"))}
        db = sqlite3.connect((root/"runtime/data/edith.db").resolve().as_uri()+"?mode=ro",uri=True)
        try:
            stored = dict(db.execute("SELECT turn_id,content FROM context_snapshots WHERE extraction_method='saved_captures'"))
        finally:
            db.close()
        meta[root.name]=[r for r in data if r["event"] in ("start","end","thermal","thermal_stop")]
        backend = data[0].get("backend","gpu24")
        for r in data:
            if r["event"] != "trial":
                continue
            ident = (r["bundle"],r["stage"])
            assert ident not in rows and r["stage"] in ("clean","edit","repeat")
            case = cases[r["bundle"]]
            assert r["expected"] == case["before" if r["stage"]=="clean" else "after"]
            # Independent entire-context check against the frozen fixture, not the rule cache.
            blocks = []
            for j,name in enumerate(("Linden.docx","Alder.docx")):
                body = (case["revised"] if j==case["edit"] and r["stage"]!="clean" else case["original"][j])
                path = root.resolve() / f"bundle-{r['bundle']:02}" / name
                blocks.append(f"[S{j+1}] {name}\nSource: {path}\nCoverage: partial\n{body}")
            gold_context = "\n\n".join(blocks)
            p = lead_pair(r["answer"],r["field"])
            rows[ident] = dict(r, lead=p, backend=backend, identical_context=stored.get(r["turn"])==gold_context)
    return list(rows.values()), meta


def report(rows):
    out = {}
    for name, sub in [("all",rows)]+[(s,[r for r in rows if r["stage"]==s]) for s in ("clean","edit","repeat")]:
        c = Counter()
        for r in sub:
            c["trials"] += 1
            c["correct_evidence"] += r["correct_source_text"]
            c["exact_context"] += r["identical_context"]
            c["decoy_marker"] += r["decoy_marker"]
            c["decoy_foreground"] += r["foreground"] == "Juniper"
            c["same_foreground_at_return"] += r["same_foreground_on_return"]
            c["reference_correct"] += r["reference"] == r["expected"]
            c["strict_correct"] += r["exact_tagged_pass"]
            c["lead_correct"] += r["lead"] == r["expected"]
            c["lead_wrong"] += r["lead"] is not None and r["lead"] != r["expected"]
            c["lead_unparsed"] += r["lead"] is None
            c["over_two_nonblank_lines"] += sum(bool(line.strip()) for line in r["answer"].splitlines()) > 2
            c["edith_extractions"] += len(r["actual_reads"])
            c["rule_extractions"] += len(r["rule_reads"])
            c["only_edited_file_read"] += r["expected_edit"] is not None and r["actual_reads"] == [r["expected_edit"]]
        out[name] = dict(c)
    for b in ("cpu","gpu24"):
        ms = [r["ms"] for r in rows if r["backend"]==b]
        if ms:
            out[b] = {"n":len(ms),"median_ms":round(median(ms),1)}
    out["by_layout"] = {
        layout: {"scored_returns":len(group),"both_leading_values_correct":sum(r["lead"]==r["expected"] for r in group)}
        for layout in ("labels","header","legend","cards")
        if (group:=[r for r in rows if r["layout"]==layout])
    }
    unavailable=[(r,j) for r in rows for j,v in enumerate(r["expected"]) if v=="unknown"]
    out["missing_mapping"]={"source_decisions":len(unavailable),"unknown_given":sum(
        r["lead"] is not None and r["lead"][j]=="unknown" for r,j in unavailable)}
    by_bundle={i:[r for r in rows if r["bundle"]==i] for i in {r["bundle"] for r in rows}}
    out["bundles"]={"represented":len(by_bundle),"all_three_leads_correct":sum(
        len(g)==3 and all(r["lead"]==r["expected"] for r in g) for g in by_bundle.values()),
        "at_least_one_wrong_explicit_lead":sum(any(r["lead"] is not None and r["lead"]!=r["expected"]
                                                  for r in g) for g in by_bundle.values())}
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("runs",nargs="+",type=Path)
    parser.add_argument("--issues",action="store_true")
    opt=parser.parse_args()
    assert lead_pair("[S1] Value: 2,167\n[S2] unknown","actual") == ["2167","unknown"]
    assert lead_pair("[S1] forecast: 2167\n[S2] 3126","actual") is None
    assert lead_pair("[S1] 2167\n[S1] 3126","actual") is None
    rows,meta=load(opt.runs)
    print(json.dumps(report(rows),indent=2))
    if opt.issues:
        for r in rows:
            if r["lead"] != r["expected"] or not r["correct_source_text"] or r["decoy_marker"]:
                print(r["bundle"],r["stage"],r["expected"],r["lead"],repr(r["answer"]))
