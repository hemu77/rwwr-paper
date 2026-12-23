"""Rechecks the arithmetic behind the published statistics. Standard library only. python -B check.py"""
import csv, json, math
from pathlib import Path
HERE = Path(__file__).resolve().parent
N = {"stated": 153, "deleted": 57, "never": 81, "all": 291}
def sign(g, l):
    n = g + l
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(min(g, l) + 1)) / 2 ** n) if n else 1.0
def holm(rows):
    floor = 0
    for rank, i in enumerate(sorted(range(len(rows)), key=lambda i: rows[i]["p"])):
        floor = max(floor, min(1, (len(rows) - rank) * rows[i]["p"]))
        assert math.isclose(floor, rows[i]["p_holm"], rel_tol=1e-9)
def main():
    s = json.loads((HERE / "stats.json").read_text(encoding="utf-8")); done = 0
    for reader, x in s.items():
        if "totals" not in x: continue
        for t in x["totals"].values():
            assert t["stated"] == t["changed"] + t["kept"] + t["new"] and t["all"] == t["stated"] + t["deleted"] + t["never"]
        for c in x["planned"] + x["exploratory"]:
            pair, group = c["contrast"].rsplit(", ", 1); a, b = pair.split(" - ")
            assert c["a"] == x["totals"][a][group] and c["b"] == x["totals"][b][group] and c["n"] == N[group]
            assert c["gains"] - c["losses"] == c["a"] - c["b"] and math.isclose(c["points"], 100 * (c["a"] - c["b"]) / c["n"], abs_tol=.006); done += 1
        holm(x["planned"])
        for p in x["totals"]: assert sum(k[p] for k in x["by_kind_of_source"].values()) == x["totals"][p]["all"]
    v = json.loads((HERE / "stats-value-check.json").read_text(encoding="utf-8"))
    for x in v.values():
        for c in x["planned"]:
            pair, views = c["contrast"].rsplit(", ", 1); a, b = pair.split(" - "); k = {"4 views": "four", "5 views": "five"}[views]
            assert c["a"] == x["policies"][a][k] and c["b"] == x["policies"][b][k] and c["gains"] - c["losses"] == c["a"] - c["b"]
            assert math.isclose(sign(c["gains"], c["losses"]), c["p"], rel_tol=1e-9); done += 1
        holm(x["planned"])
    s8 = json.loads((HERE / "stats-prompts.json").read_text(encoding="utf-8"))
    for reader, x in s8.items():
        for t in x["totals"].values(): assert t["all"] == t["stated"] + t["deleted"] + t["never"]
        for arm in ("both", "both+check", "hidden", "hidden+check"):
            assert all(x["totals"]["earlier-" + arm][g] == s[reader]["totals"][arm][g] for g in N)
        for c in x["planned"] + x["exploratory"]:
            assert c["gains"] - c["losses"] == c["a"] - c["b"]; done += 1
        t = x["totals"]; pairs = (("strict-both+check", "strict-hidden+check"), ("examples-both+check", "examples-hidden+check"), ("strict-hidden+check", "earlier-both+check"))
        for c, (a, b) in zip(x["planned"], pairs): assert (c["a"], c["b"]) == (t[a]["deleted"], t[b]["deleted"])
        holm(x["planned"])
    for x in json.loads((HERE / "stats-second-review.json").read_text(encoding="utf-8")).values():
        for y in x.values(): holm(y); done += len(y)
    rows = list(csv.DictReader(open(HERE / "section-numbers.csv", encoding="utf-8", newline=""))); w = [r for r in rows if int(r["numbers"])]
    assert s["sections"] == dict(repositories=len({r["repository"] for r in rows}), sections=len(rows), with_numbers=len(w), lost_a_number=sum(int(r["gone"]) > 0 for r in w), numbers=sum(int(r["numbers"]) for r in rows), gone=sum(int(r["gone"]) for r in rows))
    print(done, "contrasts and the section counts agree. PASS")
if __name__ == "__main__": main()
