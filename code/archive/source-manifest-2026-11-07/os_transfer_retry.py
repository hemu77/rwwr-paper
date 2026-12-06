"""Infrastructure retry only: stage the same GGUF on ephemeral disk, preserve original attempt."""
import datetime, json, os, shutil, sys, tempfile, time
from pathlib import Path
import os_receipts as trial
from replicate import HERE, STOCK, enc, sha

end=sys.argv[1]
assert os.name=="posix" and 115<datetime.datetime.fromisoformat(end).timestamp()-time.time()<310
old=HERE/"os01"; target=HERE/"os02"
assert (old/"frozen.json").is_file() and not (old/"rows.jsonl").exists() and not target.exists()
prior=json.loads((old/"frozen.json").read_bytes())
assert prior["code_sha"]==sha(Path(trial.__file__))
target.mkdir()
with tempfile.TemporaryDirectory(prefix="edith-staged-") as td:
    root=Path(td); home=root/HERE.name; home.mkdir(); out=home/"os01"
    check=root/"fixtures";check.mkdir()
    assert json.loads(enc(list(trial.samples(check))))==prior["cases"]
    (home/"public01").mkdir()
    shutil.copyfile(HERE/"public01/result.json",home/"public01/result.json")
    print("IDENTICAL 16 PACKETS; STAGING",flush=True)
    model=root/"Qwen3-4B-Q4_K_M.gguf";shutil.copyfile(HERE.parent/model.name,model)
    assert sha(model)==STOCK
    print("LOCAL STOCK HASH VERIFIED",flush=True)
    trial.HERE=home
    try:trial.main(end)
    finally:
        if out.is_dir():
            for artifact in out.iterdir():
                if artifact.is_file():shutil.copyfile(artifact,target/artifact.name)
    assert (target/"frozen.json").read_bytes()==(old/"frozen.json").read_bytes()
    print("DURABLE OS TRANSFER",flush=True)
