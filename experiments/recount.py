"""Emit disclosure-limited summaries from preserved pilot outputs, never raw cases.

Usage (custodian): python recount.py RESEARCH_ROOT
The only output is aggregate JSON on stdout. No inference or third-party packages.
"""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from math import comb
from pathlib import Path


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines()]


def paired(left, right):
    require(left.keys() == right.keys() and left, "unmatched stock and candidate cases")
    require(all(type(v) is bool for v in [*left.values(), *right.values()]), "not a boolean score")
    tally = Counter((left[k], right[k]) for k in left)
    gains, losses = tally[False, True], tally[True, False]
    discordant = gains + losses
    p = min(1., 2 * sum(comb(discordant, i) for i in range(min(gains, losses) + 1)) / 2**discordant)
    return dict(n=len(left), both=tally[True, True], stock_only=losses, candidate_only=gains,
                neither=tally[False, False], stock_correct=sum(left.values()),
                candidate_correct=sum(right.values()), exact_unadjusted_p=p)


def keyed(entries, key, value):
    result = {}
    for row in entries:
        k = key(row)
        require(k not in result, "duplicate observation")
        result[k] = value(row)
    return result


def strict_answer(raw):
    def unique(pairs):
        if len(pairs) != len(dict(pairs)):
            raise ValueError("duplicate field")
        return dict(pairs)
    try:
        obj = json.loads(raw, object_pairs_hook=unique)
    except (TypeError, ValueError):
        return None
    if isinstance(obj, dict) and set(obj) == {"answer", "reason"} and all(type(v) is str for v in obj.values()):
        return obj["answer"]
    return None


def recount(root):
    fingerprints = {}

    def asset(key, path):
        f = root / path
        fingerprints[key] = digest(f)
        return f

    first = {}
    for arm in ("stock", "candidate", "stock_after"):
        f = asset("first/" + arm, f"adapter-trial-2026-11-04/remote-results/run01/{arm}_test.jsonl")
        first[arm] = keyed(rows(f), lambda r: r["id"], lambda r: r["correct"])
    initial = {arm: paired(first["stock"], first[arm]) for arm in ("candidate", "stock_after")}

    inp = Path("qwen-evidence-paper-2026-11-13/statistics/inputs")
    adapters = rows(asset("trained/analysis-input", inp / "adapter.jsonl"))
    families = {"literal", "arithmetic", "permission", "freshness", "binding", "receipt"}
    require({r["family"] for r in adapters} == families, "unexpected family")
    require({r["backend"] for r in adapters} == {"Q4", "NF4"} and
            {r["arm"] for r in adapters} == {"candidate", "stock"}, "unexpected adapter arm")
    for r in adapters:
        correct = r["ended"] is True and strict_answer(r["output"]) == r["expected"]
        require(correct is r["saved_correct"], "strict regrade differs")
    trained = {}
    for backend in ("NF4", "Q4"):
        trained[backend] = {}
        for family in ["all", *sorted(families)]:
            a, b = [keyed((r for r in adapters if r["backend"] == backend and r["arm"] == arm
                           and family in ("all", r["family"])), lambda r: (r["world"], r["family"]),
                          lambda r: r["saved_correct"]) for arm in ("stock", "candidate")]
            trained[backend][family] = paired(a, b)

    direct = {}
    base = Path("direct-weight-2026-11-05/cloud-recovered/direct-weight-cloud-20261105-retry1")
    for arm in ("stock", "target", "sham", "opposite", "position", "random", "restored"):
        payload = json.loads(asset("direct/" + arm, base / (arm + "-eval.json")).read_bytes())
        direct[arm] = keyed(payload["results"], lambda r: r["case"], lambda r: r["correct"])
    direct_pairs = {arm: paired(direct["stock"], group) for arm, group in direct.items() if arm != "stock"}

    # This is a separate November population; no December annotation item enters this reducer.
    aggregates = {}
    for name, arms, metrics in [
        ("documents", {"stock", "rule", "select", "two_step", "clear", "object"}, ["saved_correct"]),
        ("natural", {"improved_rule", "default_rule", "fewshot"}, ["meaning"]),
        ("retrieval", {"links", "ptr29", "qwen_rank", "bm25", "oracle", "ptr43", "ptr17", "full"},
         ["hit", "strict", "answered"]),
    ]:
        records = rows(asset("november/" + name, inp / (name + ".jsonl")))
        require({r["arm"] for r in records} == arms, "unexpected reader arm")
        groups = {}
        for arm in sorted(arms):
            by_case = keyed((r for r in records if r["arm"] == arm), lambda r: r["case"], lambda r: r)
            require(all(type(r[k]) is bool for r in by_case.values() for k in metrics), "non-boolean metric")
            groups[arm] = {"n": len(by_case), **{k: sum(r[k] for r in by_case.values()) for k in metrics}}
            if name == "retrieval":
                bundles = defaultdict(list)
                for r in by_case.values():
                    bundles[r["bundle"]].append(r["strict"])
                require(all(len(v) == 4 for v in bundles.values()), "incomplete bundle")
                groups[arm].update(bundles=len(bundles), all_views=sum(all(v) for v in bundles.values()))
        aggregates[name] = groups
    win = rows(asset("november/windows", inp / "windows.jsonl"))
    win_map = keyed(win, lambda r: (r["run"], r["arm"], r["case"]), lambda r: r)
    require({k[:2] for k in win_map} == {(v, a) for v in ("run01","run02") for a in "ABC"},
            "unexpected Windows condition")
    aggregates["windows"] = {}
    for run, arm in sorted({k[:2] for k in win_map}):
        subset = [r for k,r in win_map.items() if k[:2] == (run,arm)]
        require(all(r["unchanged"] is True for r in subset), "readback changed its witness")
        aggregates["windows"][run + "/" + arm] = dict(n=len(subset), correct=sum(
            r["verdict"] == r["expected"] and r["code"] == r["expected_code"] for r in subset))
    patch = rows(asset("november/patch", inp / "patch.jsonl"))
    require({r["arm"] for r in patch} == {"ranked", "sham", "random"}, "unexpected intervention")
    aggregates["activation_patches"] = {}
    for arm in ("ranked","sham","random"):
        counts = Counter()
        pairs = keyed((r for r in patch if r["arm"] == arm), lambda r:(r["target"],r["donor"]), lambda r:r)
        for r in pairs.values():
            lines = r["output"].strip().splitlines()
            if lines and lines[0] in ("```", "```json") and lines[-1] == "```":
                lines = lines[1:-1]
            try:
                obj = json.loads("\n".join(lines))
            except ValueError:
                obj = {}
            for kind in ("target", "donor"):
                gold = r[kind + "_gold"]
                if (isinstance(obj,dict) and obj.get("decision") == gold["decision"] and
                    type(obj.get("value")) is type(gold["value"]) and obj.get("value") == gold["value"]):
                    counts[kind] += 1
        aggregates["activation_patches"][arm] = dict(n=len(pairs), target=counts["target"], donor=counts["donor"])
    # These are saved aggregate scores, not a new regrade. Bind the report to the actual raw dispatch log.
    cp = Path("reader-cpu-release-20261122b")
    cpu = json.loads(asset("november/synthetic-scores", cp / "scores.json").read_bytes())
    raw = asset("november/synthetic-dispatches", cp / "raw.jsonl")
    require(cpu["raw_sha256"] == digest(raw), "synthetic pilot dispatch digest mismatch")
    require(len(rows(raw)) == cpu["dispatches"], "synthetic pilot count mismatch")
    synthetic = {}
    for arm, metrics in cpu["model_arms"].items():
        require(arm in ("unfiltered", "eligible", "eligible_schema"), "unknown synthetic arm")
        synthetic[arm] = {}
        for key in ("correct_answerable", "correct_abstention", "unsupported_answers",
                    "all_three_correct", "all_twelve_correct"):
            score = metrics[key]
            require(len(score)==2 and all(type(i) is int for i in score) and 0<=score[0]<=score[1], "invalid aggregate")
            synthetic[arm][key] = score
    aggregates["synthetic_pilot_reported"] = synthetic
    return {"schema": 1, "source_file_sha256": fingerprints, "first_adapter": initial,
            "trained_adapter": trained, "direct_tensor_edit": direct_pairs, "reader_pilots": aggregates}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("research_root", type=Path)
    print(json.dumps(recount(parser.parse_args().research_root), sort_keys=True, indent=2))
