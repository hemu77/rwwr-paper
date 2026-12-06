"""Post-hoc directional replication; read raw rows, never call or grade a model anew."""
import json
import sys
from collections import Counter
from pathlib import Path


def pairs(rows):
    by_key = {(r["arm"], r["bundle"], r["variant"]): r for r in rows
              if r["receipt"] and r["variant"] in ("intact", "changed")}
    assert len(by_key) == 48
    report = {}
    for (arm, bundle, variant), first in by_key.items():
        if variant != "intact":
            continue
        changed = by_key[arm, bundle, "changed"]
        left, right = (r["gold"]["value"] for r in (first, changed))
        assert {left, right} == {"YES", "NO"}
        counts = report.setdefault(arm + ":" + left + "->" + right, Counter())
        counts["pairs"] += 1
        counts["both_correct"] += int(first["decision_value"] and changed["decision_value"])
        pred = changed["pred"] or {}
        outcome = (pred.get("value") if pred.get("decision") == "answer"
                   else pred.get("decision", "unparseable"))
        counts["changed_said_" + str(outcome)] += 1
        counts["changed_correct"] += int(changed["decision_value"])
    assert len(report) == 6 and all(c["pairs"] == 4 for c in report.values())
    return report


if __name__ == "__main__":
    print(json.dumps(pairs([json.loads(line) for line in
                            Path(sys.argv[1]).read_text().splitlines()]), sort_keys=True))
