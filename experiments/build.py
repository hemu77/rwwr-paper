"""Custodian-only materialization; public verification requires no original files."""
import argparse
import json
from pathlib import Path

from catalog import STUDIES
from recount import digest, recount, require

HERE = Path(__file__).resolve().parent


def build(root, write=False):
    index = []
    for title, source, code, finding in STUDIES:
        original = root / source
        method = "code/archive/" + code if code else None
        require(not method or (HERE.parent / method).is_file(), "missing public method: " + str(method))
        index.append(dict(study=title, source_basename=original.name, source_sha256=digest(original),
                          source_bytes=original.stat().st_size, method=method, finding=finding))
    outputs = {"historical-results.json": recount(root), "study-register.json": index}
    for f, data in outputs.items():
        content = (json.dumps(data, indent=2, sort_keys=True, ensure_ascii=False) + "\n").encode()
        if write:
            (HERE / f).write_bytes(content)
        else:
            require((HERE / f).read_bytes() == content, "custody comparison differs: " + f)
    text = ["# Historical run register", "", "The November and relation-swap results are background studies, not additional December test items. A method link can be a scorer, reporting helper or runner. Fingerprints and source sizes are in the [machine-readable register](study-register.json).", "", "| Study | Result | Public method |", "|---|---|---|"]
    for row in index:
        method = row["method"]
        link = f"[{Path(method).name}](../{method})" if method else "[Frozen pilot reporting](../results/frozen/stats.public.json); original runner not supplied here"
        text.append(f"| {row['study']} | {row['finding']} | {link} |")
    md = ("\n".join(text) + "\n").encode()
    if write:
        (HERE / "HISTORICAL_RUNS.md").write_bytes(md)
    else:
        require((HERE / "HISTORICAL_RUNS.md").read_bytes() == md, "historical register differs")
    print(f"{len(index)} historical studies/analyses; {len(outputs)} generated artifacts {'built' if write else 'byte-matched'}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("originals", type=Path)
    p.add_argument("--write", action="store_true", help="rebuild only the two generated public files")
    args = p.parse_args()
    build(args.originals, args.write)
