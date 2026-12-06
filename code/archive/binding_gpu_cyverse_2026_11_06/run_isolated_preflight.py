"""CyVerse orchestration fix: preflight runs in a child, not the process that hosts inference children."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

EXPECTED="98ddd0db77751792838dacf270000e8129066bc6b7b5cf0195921cbfdb2309c4"
PARENT="ab27b9bfa375a178d6cba48f3ad892b94b7739659dcc7aae8058ce0ffed6b328"


def sha(p):
    with p.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()


def main():
    ap=argparse.ArgumentParser()
    for n in ("kit","model","server","out"): ap.add_argument("--"+n,type=Path,required=True)
    a=ap.parse_args(); kit=a.kit.resolve(strict=True); model=a.model.resolve(strict=True); server=a.server.resolve(strict=True)
    assert sha(kit/"FILES.json")==EXPECTED and sha(model)==PARENT
    manifest=json.loads((kit/"FILES.json").read_text())
    assert all(Path(n).name==n and sha(kit/n)==h for n,h in manifest.items())
    out=a.out.resolve();out.mkdir(exist_ok=False)
    deadline=time.time()+1800
    env=dict(os.environ,CUDA_VISIBLE_DEVICES="0",PYTHONDONTWRITEBYTECODE="1",EDITH_BENCH_DEADLINE=str(deadline))
    def invoke(*args,capture=False):
        if time.time()>=deadline: raise RuntimeError("time cap reached")
        return subprocess.run([sys.executable,"-B",*map(str,args)],cwd=kit,env=env,check=True,text=True,
                              stdout=subprocess.PIPE if capture else None)
    opts=["--device","cuda","--server",server,"--model",model]
    proof=invoke("run_gpu.py","preflight",*opts,capture=True).stdout
    hw=json.loads(proof.strip().splitlines()[-1]);assert hw["device"]=="cuda" and hw["parent_sha256"]==PARENT
    (out/"hardware.json").write_text(json.dumps(hw,indent=2))
    # Wait for the short-lived preflight context to vanish; never terminate other users' processes.
    for _ in range(20):
        if not subprocess.check_output(["nvidia-smi","--query-compute-apps=pid","--format=csv,noheader,nounits"],
                                       text=True,timeout=5).strip(): break
        time.sleep(.25)
    else: raise RuntimeError("GPU not empty after preflight")
    for split in ("transfer","lockbox"):
        inp=kit/(split+".inputs.jsonl"); ranked=[]
        for seed in (1701,1747,1867):
            f=out/f"{split}-{seed}.json"
            invoke("experiment.py","--device","cuda","--seed",seed,"--inputs",inp,"--out",f);ranked.append(f)
        stock=out/(split+"-stock.jsonl")
        invoke("stock_ab.py",*opts,"--sha256",PARENT,"--inputs",inp,"--out",stock)
        invoke("grade.py","--split",split,"--ranker",*ranked,"--stock",stock,"--gateway",kit/(split+"-gateway-final.jsonl"),
               "--out",out/(split+"-scores.json"))
    assert sha(model)==PARENT
    proofs=list(out.glob("*.device-evidence.json"))
    assert len(proofs)==2 and all(json.loads(f.read_text())["host_context_gone_after_owned_exit"] for f in proofs)
    files={p.name:sha(p) for p in sorted(out.iterdir())}
    assert len(files)==13
    (out/"COMPLETE.json").write_text(json.dumps(files,indent=2))
    print("COMPLETE: six fits, 64 stock calls, two independently closed GPU contexts",flush=True)


if __name__=="__main__": main()
