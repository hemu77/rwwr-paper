"""Offline checks of the published aggregates: counts, exact sign tests, Holm corrections and plan hashes. No model calls."""
import hashlib, json, math
from pathlib import Path

HERE = Path(__file__).resolve().parent


def sign(g, l):
    n = g + l
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(min(g, l) + 1)) / 2**n) if n else 1.0


def policies(t):
    done = 0
    for block in (t["added_policies"]["confirmation"], t["grammar"]):
        for reader in block.values():
            q = reader["planned"]
            floor = 0
            for rank, i in enumerate(sorted(range(len(q)), key=lambda i: q[i]["p"])):
                x = q[i]
                left, rest = x["contrast"].split(" - ")
                right, views = rest.rsplit(", ", 1)
                key = {"4 views": "four", "5 views": "five"}[views]
                assert x["a"] == reader["policies"][left][key] and x["b"] == reader["policies"][right][key]
                assert x["gains"] - x["losses"] == x["a"] - x["b"]
                assert math.isclose(sign(x["gains"], x["losses"]), x["p"], rel_tol=1e-9)
                floor = max(floor, min(1, (len(q) - rank) * x["p"]))
                assert math.isclose(floor, x["p_holm"], rel_tol=1e-9)
                done += 1
    return done


def main():
    s = json.loads((HERE / "stats.json").read_text(encoding="utf-8"))
    done = policies(json.loads((HERE / "stats-policies.json").read_text(encoding="utf-8")))
    for test in ("name_free", "confirmation"):
        n = s[test]["pairs"]
        for reader, modes in s[test]["readers"].items():
            for mode in modes.values():
                q = mode["planned"]
                order = sorted(range(len(q)), key=lambda i: q[i]["p"])
                floor = 0
                for rank, i in enumerate(order):
                    x = q[i]
                    assert x["gains"] - x["losses"] == x["a"] - x["b"]
                    assert math.isclose(100 * (x["a"] - x["b"]) / n, x["points"], abs_tol=0.006)
                    assert math.isclose(sign(x["gains"], x["losses"]), x["p"], rel_tol=1e-9)
                    floor = max(floor, min(1, (len(q) - rank) * x["p"]))
                    assert math.isclose(floor, x["p_holm"], rel_tol=1e-9)
                    done += 1
                assert all(0 <= c["all_views"] <= n for c in mode["cells"].values())
    for plan, freeze in (("plan-name-free.md", "freeze-name-free.sha256"), ("plan-confirmation.md", "freeze-confirmation.sha256"),
                         ("plan-added-policies.md", "freeze-added-policies.sha256"), ("plan-grammar.md", "freeze-grammar.sha256")):
        listed = (HERE / freeze).read_text().split()
        assert hashlib.sha256((HERE / plan).read_bytes()).hexdigest() in listed, plan
        names = dict(zip(listed[1::2], listed[::2]))
        for name, digest in names.items():
            f = HERE / "code" / name
            if f.is_file():
                assert hashlib.sha256(f.read_bytes()).hexdigest() == digest, name
                done += 1
    print(f"OK: {done} contrasts and frozen files verified.")


if __name__ == "__main__":
    main()
