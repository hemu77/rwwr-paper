"""Public checks of links, totals and cross-artifact consistency; no model calls."""
import json
import re
from pathlib import Path
from recount import paired, require

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def verify():
    result = json.loads((HERE / "historical-results.json").read_bytes())
    register = json.loads((HERE / "study-register.json").read_bytes())
    frozen = json.loads((ROOT / "results/frozen/stats.public.json").read_bytes())
    require(len({r["study"] for r in register}) == len(register), "duplicate registered study")
    require(all(re.fullmatch("[0-9a-f]{64}", r["source_sha256"]) and r["source_bytes"] > 0
                and (not r["method"] or (ROOT / r["method"]).is_file()) for r in register), "bad source/method")
    for md in ["README.md", "HISTORICAL_RUNS.md"]:
        text = (HERE / md).read_text(encoding="utf-8")
        for uri in re.findall(r"\]\(([^)]+)\)", text):
            require((HERE / uri).is_file(), "broken evidence link: " + uri)
    for r in register:
        require(f"| {r['study']} | {r['finding']} |" in (HERE / "HISTORICAL_RUNS.md").read_text(encoding="utf-8"),
                "historical register missing a study")
    families = {"Approval":"permission", "Arithmetic":"arithmetic", "Binding":"binding",
                "Freshness":"freshness", "Literals":"literal", "Receipts":"receipt"}
    for backend, cells in result["trained_adapter"].items():
        require(set(cells) == set(families.values()) | {"all"}, "incomplete adapter families")
        for key in ("both", "stock_only", "candidate_only", "neither", "n"):
            require(cells["all"][key] == sum(cells[v][key] for v in families.values()), "family sum differs")
        if backend == "Q4":
            for old, new in families.items():
                wanted = frozen["earlier"]["q4_weight_edit"]["by_family"][old]
                require([cells[new][x] for x in ("n","stock_correct","candidate_correct")] ==
                        [wanted[x] for x in ("denominator","q4_stock","q4_candidate")], "frozen Q4 mismatch")
    for cells in [result["first_adapter"], result["direct_tensor_edit"], *result["trained_adapter"].values()]:
        for v in cells.values():
            a,b={},{}
            for i,j,k in [(True,True,"both"),(True,False,"stock_only"),(False,True,"candidate_only"),(False,False,"neither")]:
                for _ in range(v[k]):
                    idx=len(a); a[idx]=i; b[idx]=j
            require(paired(a,b)==v,"inconsistent paired counts")
    try:
        paired({"one": True},{"two": True})
    except ValueError:
        pass
    else:
        raise AssertionError("unmatched observations accepted")
    require(set(result["direct_tensor_edit"])=={"sham","target","random","position","opposite","restored"},
            "incomplete direct-edit controls")
    for phase, rows in [("original", frozen["execution_coverage"]), ("post-close", frozen["post_close_followup"]["formats"])]:
        for name, record in rows.items():
            if phase == "original":
                planned, returned, status = record["planned"], record["terminal_replies"], record["disposition"]
            else:
                planned, returned, status = record["expected"],record["observed"],record["status"]
                if returned == 0:
                    require(all(c["allviews"] is None for c in record["natural"].values()), "unserved reader scored")
            require(0 <= returned <= planned, "invalid coverage")
            print(f"{phase:10} {name:32} {returned:4}/{planned} replies | {status}")
    print(f"OK: {len(register)} historical register entries; paired results, method links and serving blocks verified.")


if __name__ == "__main__":
    verify()
