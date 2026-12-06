"""Infrastructure-only replay. Original prompts, runner, stock GGUF and frozen cases remain immutable."""
import datetime, json, os, shutil, signal, statistics, subprocess, sys, tempfile, time
from pathlib import Path

import os_receipts as trial
from replicate import HERE, STOCK, enc, sha


def main(deadline):
    remaining = datetime.datetime.fromisoformat(deadline).timestamp() - time.time()
    assert os.name == "posix" and 180 < remaining <= 1200
    frozen = (HERE / "os01/frozen.json").read_bytes()
    assert (HERE / "os02/frozen.json").read_bytes() == frozen
    bank = json.loads(frozen)
    assert sha(Path(trial.__file__)) == bank["code_sha"]
    query = ["nvidia-smi", "--query-gpu=name,uuid", "--format=csv,noheader"]
    gpu = subprocess.check_output(query, text=True).strip()
    assert "A16" in gpu and "\n" not in gpu and shutil.which("ollama")
    dest = HERE / "os03"; dest.mkdir(exist_ok=False)
    (dest / "environment.json").write_bytes(enc(dict(gpu=gpu, deadline=deadline, sha=STOCK,
                                                    version=subprocess.check_output(["ollama","--version"],text=True))))
    def timeout(sig, frame):
        raise TimeoutError("research deadline")
    signal.signal(signal.SIGALRM, timeout); signal.alarm(int(remaining))
    try:
        with tempfile.TemporaryDirectory(prefix="edith-frozen-exits-") as tmp:
            root = Path(tmp); home = root / HERE.name; home.mkdir()
            (home / "public01").mkdir()
            shutil.copyfile(HERE / "public01/result.json", home / "public01/result.json")
            print("Staging the frozen model from the Data Store", flush=True)
            model = root / "Qwen3-4B-Q4_K_M.gguf"
            shutil.copyfile(HERE.parent / model.name, model); assert sha(model) == STOCK
            out = home / "os01"
            trial.HERE = home
            try:
                print("Verified hash; starting original 16-case runner", flush=True)
                trial.main(deadline)
            finally:
                if out.exists():
                    for p in out.iterdir():
                        if p.is_file(): shutil.copyfile(p, dest / p.name)
            assert (dest / "frozen.json").read_bytes() == frozen
            cases = {(c["tool"], c["variant"]): c for c in bank["cases"]}
            raw = [json.loads(s) for s in (dest / "rows.jsonl").read_text().splitlines()]
            assert len({(r["tool"],r["variant"]) for r in raw}) == len(raw) == len(cases) == 16
            scores = {}; wrong = []; elapsed = []
            for r in raw:
                c = cases[r["tool"],r["variant"]]; assert c == {k:r[k] for k in c}
                parsed = json.loads(r["raw"]) if r["reason"] == "stop" else {}
                pred = [parsed.get("decision"), parsed.get("value")]; assert pred == r["pred"]
                scores[r["variant"]] = scores.get(r["variant"],0) + int(pred == c["gold"])
                if pred != c["gold"]: wrong.append([r["tool"],r["variant"],pred])
                elapsed.append(r["seconds"])
            result = json.loads((dest / "result.json").read_bytes())
            assert result["model_exact"] == scores and result["rows_sha256"] == sha(dest/"rows.jsonl")
            assert result["host_exact"] == sum(c["host"] == c["gold"] for c in cases.values()) == 16
            recap = dict(scores=scores,misses=wrong,median_seconds=statistics.median(elapsed),
                         range_seconds=[min(elapsed),max(elapsed)],rows_sha256=result["rows_sha256"])
            (dest / "independent-recount.json").write_bytes(enc(recap))
            print("VERIFIED RECOUNT",json.dumps(recap),flush=True)
    finally:
        signal.alarm(0)

if __name__ == "__main__": main(sys.argv[1])
