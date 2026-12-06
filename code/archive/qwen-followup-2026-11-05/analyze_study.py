"""Validate the frozen four-arm run; report strata, not one intelligence score."""
import hashlib
import json
from pathlib import Path
import random
import statistics

from run_study import grade

ROOT = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    run = ROOT / "remote-results/negative-control/followup01"
    status = read(run / "completion.json")
    assert status["status"] == "complete" and status["completed"] == 176
    assert status["parent_unchanged"] is True
    manifest = read(run / "manifest.json")
    assert manifest["cases_sha256"] == hashlib.sha256((ROOT / "frozen-cases.json").read_bytes()).hexdigest()
    assert manifest["runner_sha256"] == hashlib.sha256((ROOT / "run_study.py").read_bytes()).hexdigest()
    cases = {c["id"]: c for c in read(ROOT / "frozen-cases.json")["rows"]}
    records = [json.loads(line) for line in (run / "responses.jsonl").read_text().splitlines()]
    pairs = {(r["id"], r["arm"]): r for r in records}
    assert len(records) == len(pairs) == 176
    assert set(pairs) == {(key, arm) for key in cases for arm in "ABCD"}
    assert [(r["id"], r["arm"]) for r in records] == [tuple(x) for x in read(run / "schedule.json")]
    for r in records:
        assert r["expected"] == cases[r["id"]]["expected"]
        rescored = grade(r["answer"], r["expected"], r["eos"])
        assert all(r[k] == v for k, v in rescored.items())
        assert r["ms"] > 0 and r["new_tokens"] > 0 and r["input_tokens"] <= 1800
    summary = {"validation": "176 unique records, frozen cases/runner, schedule and grades verified",
               "completion": status, "strata": {}, "comparisons": {}}
    for stratum, denominator in (("core",24),("ocr",8),("policy",12)):
        summary["strata"][stratum] = {}
        for arm in "ABCD":
            selected = [r for r in records if r["stratum"] == stratum and r["arm"] == arm]
            assert len(selected) == denominator
            latencies = sorted(r["ms"] for r in selected)
            # Predeclared descriptive linear-interpolated percentile, not an interval estimate.
            position = .95 * (len(latencies) - 1)
            lower = int(position); weight = position - lower
            p95 = latencies[lower] * (1-weight) + latencies[min(lower+1,len(latencies)-1)] * weight
            summary["strata"][stratum][arm] = {
                "correct":sum(r["correct"] for r in selected), "n":denominator,
                "schema_complete":sum(r["schema_complete"] for r in selected),
                "median_ms":statistics.median(latencies), "p95_ms":p95,
                "max_allocated_mib":max(r["peak_allocated_mib"] for r in selected),
                "max_reserved_mib":max(r["peak_reserved_mib"] for r in selected)}
        for left,right in (("A","B"),("B","D"),("A","C")):
            keys = [k for k,c in cases.items() if c["stratum"] == stratum]
            summary["comparisons"][f"{stratum}-{right}-minus-{left}"] = {
                "gains":[k for k in keys if not pairs[k,left]["correct"] and pairs[k,right]["correct"]],
                "losses":[k for k in keys if pairs[k,left]["correct"] and not pairs[k,right]["correct"]]}
    (ROOT / "summary.json").write_text(json.dumps(summary,indent=2))
    failures = [{**r,"evidence":cases[r["id"]]["evidence"],"question":cases[r["id"]]["question"]}
                for r in records if not r["correct"]]
    (ROOT / "all_failures.json").write_text(json.dumps(failures,indent=2))
    # All outputs included. No names, scores, gold or hardware in the blinded packet.
    rng = random.Random(81105)
    shuffled = records.copy(); rng.shuffle(shuffled)
    packet=[]; mapping={}
    for index,r in enumerate(shuffled,1):
        token = f"J{index:03d}"; c=cases[r["id"]]
        packet.append({"response_id":token,"question":c["question"],"evidence":c["evidence"],"response":r["answer"]})
        mapping[token]={"case":r["id"],"arm":r["arm"]}
    (ROOT / "blind-judge-packet.json").write_text(json.dumps(packet,indent=2))
    (ROOT / "blind-judge-key.json").write_text(json.dumps(mapping,indent=2))
    print(json.dumps(summary,indent=2))


if __name__ == "__main__":
    main()
