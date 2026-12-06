"""One entry point for hash-checked preflight and a bounded, no-download replication."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from grade import COMMIT, ROOT, corpus
from experiment import digest

PARENT="ab27b9bfa375a178d6cba48f3ad892b94b7739659dcc7aae8058ce0ffed6b328"


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=("preflight","run"))
    p.add_argument("--device",required=True,choices=("cpu","cuda"))
    p.add_argument("--server",type=Path,required=True)
    p.add_argument("--model",type=Path,required=True)
    p.add_argument("--out",type=Path)
    a=p.parse_args()
    hashes=json.loads((ROOT/"FILES.json").read_text())
    for name,h in hashes.items():
        if Path(name).name!=name or digest(ROOT/name)!=h: p.error("kit checksum failed: "+name)
    for split in COMMIT: corpus(split)
    server=a.server.resolve(strict=True)
    model=a.model.resolve(strict=True)
    with model.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=PARENT: p.error("model differs from matched CPU parent")
    env={**os.environ,"HF_HUB_OFFLINE":"1","TRANSFORMERS_OFFLINE":"1","PYTHONDONTWRITEBYTECODE":"1"}
    hw={"device":a.device,"parent_sha256":PARENT,"server_sha256":digest(server),"python":sys.version}
    if a.device=="cuda":
        import cupy as cp
        if cp.cuda.runtime.getDeviceCount()!=1: p.error("select exactly one GPU using your scheduler")
        hw["gpu"]=cp.cuda.runtime.getDeviceProperties(0)["name"].decode()
        if not bool((cp.asarray([2])*3==6).get()[0]): p.error("CuPy arithmetic preflight failed")
        subprocess.run(["nvidia-smi","--query-gpu=name,uuid,driver_version,memory.total","--format=csv"],check=True)
        devices=subprocess.check_output([str(server),"--list-devices"],stderr=subprocess.STDOUT,text=True)
        if "CUDA0" not in devices: p.error("llama-server lacks CUDA0; refusing silent CPU fallback")
    print(json.dumps(hw),flush=True)
    if a.mode=="preflight": return
    if not a.out: p.error("--out must name a new persistent directory for run mode")
    out=a.out.resolve()
    out.mkdir(parents=True,exist_ok=False)
    env["EDITH_BENCH_DEADLINE"]=str(time.time()+100*60)
    def invoke(*args):
        if time.time()>float(env["EDITH_BENCH_DEADLINE"]): raise RuntimeError("compute deadline reached")
        subprocess.run([sys.executable,"-B",*map(str,args)],cwd=ROOT,env=env,check=True)
    (out/"hardware.json").write_text(json.dumps(hw,indent=2))
    for split in COMMIT:
        inp=ROOT/(split+".inputs.jsonl")
        ranked=[]
        for seed in (1701,1747,1867):
            pred=out/f"{split}-{seed}.json"
            invoke("experiment.py","--device",a.device,"--seed",seed,"--inputs",inp,"--out",pred)
            ranked.append(pred)
        stock=out/f"{split}-stock.jsonl"
        invoke("stock_ab.py","--device",a.device,"--server",server,"--model",model,"--sha256",PARENT,
               "--inputs",inp,"--out",stock)
        invoke("grade.py","--split",split,"--ranker",*ranked,"--stock",stock,
               "--gateway",ROOT/f"{split}-gateway-final.jsonl","--out",out/f"{split}-scores.json")
    with model.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=PARENT: raise RuntimeError("parent integrity failed")
    result={f.name:digest(f) for f in sorted(out.iterdir()) if f.is_file()}
    (out/"COMPLETE.json").write_text(json.dumps(result,indent=2))
    print("Result files saved and hashed. Release the provider allocation separately.")


if __name__=="__main__": main()
