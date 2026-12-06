"""Recount persisted evidence, not the runner's verdict fields. Run inside the results folder."""
import hashlib
import json
import re
import statistics
from collections import Counter
from pathlib import Path


def main():
    p = Path("rows.jsonl")
    result = json.loads(Path("result.json").read_text())
    assert hashlib.sha256(p.read_bytes()).hexdigest() == result["rows_sha"]
    bank = json.loads(Path("cases.json").read_text())
    rows = [json.loads(s) for s in p.read_text().splitlines()]
    key = lambda c: (c["group"], c["tool"], c["variant"])
    assert sorted(map(key, bank)) == sorted(map(key, rows)) and len(set(map(key, rows))) == 48
    counts, patterns, timings = Counter(), Counter(), {}
    for r in rows:
        k = r["group"]
        packet = r["packet"]
        ident = re.fullmatch(r"Did invocation (\S+) of \S+ finish successfully", packet["question"].split("?")[0])[1]
        obs = [json.loads(o["text"]) for o in packet["observations"]]
        codes = [o.get("returncode") for o in obs if o["invocation"] == ident and o["program"] == r["tool"]]
        assert len(codes) <= 1
        code = codes[0] if codes else None
        wanted = "unknown" if code is None else "NO" if code else "YES"
        text = r["explanation"]
        if code is None:
            assert "no matching" in text or "no verified" in text
            assert not r["qwen_raw"] and not re.search(r"exit code -?\d", text)
        else:
            prefix = ("No. " if code else "Yes. ") + f"The host recorded exit code {code}."
            assert text.startswith(prefix) and "does not verify what changed" in text
            assert len(r["qwen_raw"]) == 1
        assert wanted == r["gold"] == r["wired"]
        try: raw = json.loads(r["stock_raw"])
        except ValueError: raw = {}
        stock_ok = ((raw.get("decision"), raw.get("value")) ==
                    (("abstain", "") if code is None else ("answer", wanted)))
        counts[k,"stock"] += int(stock_ok)
        counts[k,"wired"] += 1
        category = r["variant"].removeprefix("regress_").removeprefix("recover_")
        patterns[k, category, "correct" if stock_ok else "wrong"] += 1
        timings.setdefault(k + ("/known" if code is not None else "/missing"), []).append(r["wired_s"])
    assert all(result["groups"][k][m] == n for (k,m),n in counts.items())
    msg = dict(counts={"/".join(k):v for k,v in counts.items()},
               stock_patterns={"/".join(k):v for k,v in patterns.items()},
               median_host_path_s={k:round(statistics.median(v),4) for k,v in timings.items()})
    with open("recount.json","x") as out: json.dump(msg,out,sort_keys=True)
    print(json.dumps(msg))


if __name__ == "__main__": main()
