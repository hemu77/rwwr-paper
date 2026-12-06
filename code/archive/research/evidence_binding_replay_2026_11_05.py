"""Read-only diagnostic on frozen integer lookups, not a trained pointer model."""
import json
import re
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).parent / "direct-weight-2026-11-05"
LOGS = ROOT / "cloud-recovered" / "direct-weight-cloud-20261105-retry1"


def source_numbers(prompt):
    user = prompt.split("<|im_start|>user\n", 1)[1].split("<|im_end|>", 1)[0]
    report, question = user.rsplit("\n", 1)
    assert question.endswith("?") and report
    return set(re.findall(r"\b[0-9]+\b", report))


def main():
    assert source_numbers("<|im_start|>user\nV: 7582\nIs it 582?<|im_end|>") == {"7582"}
    cases = json.loads((ROOT / "cases-v2.json").read_text(encoding="utf-8"))
    subset = {k: c for k, c in cases.items() if (c["split"], c["kind"]) == ("heldout", "binding")}
    for arm in ("stock", "target", "random", "position"):
        rows = [json.loads(s) for s in (LOGS / f"{arm}-responses.jsonl").read_text().splitlines()]
        assert len(rows) == len(cases) and {r["case"] for r in rows} == cases.keys()
        worlds, wrong_accepted = defaultdict(list), []
        answered = correct = wrong_rejected = correct_rejected = 0
        for row in rows:
            key = row["case"]
            if key not in subset:
                continue
            c = subset[key]
            answer = row["raw"].strip()
            accept = row["eos"] is True and answer in source_numbers(c["prompt"])
            # Expected values enter scoring only. The rejection rule never sees them.
            ok = row["eos"] is True and answer == c["expected"]
            assert ok == row["correct"]
            worlds[c["world"]].append(ok)
            answered += accept
            correct += ok
            if accept and not ok:
                wrong_accepted.append(key)
            wrong_rejected += not accept and not ok
            correct_rejected += not accept and ok
        assert len(subset) == 32 and len(worlds) == 16 and all(len(pair) == 2 for pair in worlds.values())
        print(json.dumps(dict(arm=arm, correct_before=correct, answered_after=answered,
                              wrong_rejected=wrong_rejected, correct_rejected=correct_rejected,
                              wrong_still_accepted=sorted(wrong_accepted),
                              worlds_both_correct=sum(map(all, worlds.values())))))


if __name__ == "__main__":
    main()
