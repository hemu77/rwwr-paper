"""Keep frozen finish_os + os_receipts untouched. Only increase timeout for the unscored one-token warm-up."""
import json, shutil, sys, tempfile, time, datetime
from pathlib import Path
import finish_os, os_receipts
from replicate import HERE, sha, enc


def run(end):
    until=datetime.datetime.fromisoformat(end).timestamp()
    assert 200<until-time.time()<1200 and not (HERE/"os03/rows.jsonl").exists()
    dest=HERE/"os04"; dest.mkdir(exist_ok=False)
    original=os_receipts.urlopen
    def transport(req,timeout):
        if req.full_url.endswith("/api/generate") and req.data:
            body=json.loads(req.data)
            if body.get("prompt")=="OK" and body.get("options",{}).get("num_predict")==1:
                timeout=min(120,until-time.time()-45)
        return original(req,timeout=timeout)
    os_receipts.urlopen=transport
    with tempfile.TemporaryDirectory(prefix="edith-replay-isolation-") as temp:
        root=Path(temp); mirror=root/HERE.name;mirror.mkdir()
        for rel in ("os01/frozen.json","os02/frozen.json","public01/result.json"):
            p=mirror/rel;p.parent.mkdir();shutil.copyfile(HERE/rel,p)
        print("STAGING STOCK, COLD TRANSPORT RETRY",flush=True)
        model="Qwen3-4B-Q4_K_M.gguf";shutil.copyfile(HERE.parent/model,root/model)
        finish_os.HERE=mirror
        try:finish_os.main(end)
        finally:
            result_dir=mirror/"os03"
            if result_dir.is_dir():
                for file in result_dir.iterdir():
                    if file.is_file():shutil.copyfile(file,dest/file.name)
            os_receipts.urlopen=original
        assert sha(dest/"frozen.json")==sha(HERE/"os01/frozen.json")
        assert (dest/"independent-recount.json").is_file()
        (dest/"transport.json").write_bytes(enc(dict(warmup_seconds=120,scored_request_seconds=25,
                                                       source_sha=sha(Path(os_receipts.__file__)))))
        print("PERSISTENT RECOUNT", (dest/"independent-recount.json").read_text(),flush=True)

if __name__=="__main__":run(sys.argv[1])
