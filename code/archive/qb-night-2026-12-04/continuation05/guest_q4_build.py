"""Build only the official, pinned CUDA server inside approved scratch; CPU build is not Q4 parity."""
import os,json,shutil,subprocess as sp,time,sys
from pathlib import Path
P=Path.cwd();O=P/"qbext05";cfg=json.loads((O/"env-ready.json").read_bytes());scratch=Path(cfg["scratch"]); assert sys.platform=="linux" and (Path("/dev/nvidiactl")).exists() and scratch.is_dir()
pin="16daf82ee2e909d2432a1fecbe294f9d764991e3";dest=scratch/"qb-llama-16daf82"
env=dict(os.environ,PATH=str(scratch/"venv/bin")+":"+os.environ["PATH"],CMAKE_BUILD_PARALLEL_LEVEL="2",CUDAARCHS="86")
def run(cmd,**kw):return sp.run(cmd,env=env,check=True,**kw)
if not shutil.which("cmake",path=env["PATH"]):run([str(scratch/"venv/bin/uv"),"pip","install","--python",str(scratch/"venv/bin/python"),"cmake==3.31.6"],timeout=100)
log=O/"q4-build.log";dest.mkdir(exist_ok=True)
with log.open("a") as out:
    if not (dest/".git").exists():run(["git","init","--quiet",str(dest)],timeout=8)
    run(["git","-C",str(dest),"fetch","--depth","1","https://github.com/ggml-org/llama.cpp.git",pin],stdout=out,stderr=sp.STDOUT,timeout=200)
    actual=sp.check_output(["git","-C",str(dest),"rev-parse","FETCH_HEAD"],text=True).strip();assert actual==pin
    run(["git","-C",str(dest),"switch","--detach",pin],stdout=out,stderr=sp.STDOUT,timeout=45)
    args=["cmake","-S",str(dest),"-B",str(dest/"build"),"-G","Ninja","-DGGML_CUDA=ON","-DCMAKE_CUDA_ARCHITECTURES=86","-DGGML_NATIVE=OFF","-DLLAMA_BUILD_TESTS=OFF","-DLLAMA_BUILD_EXAMPLES=OFF","-DLLAMA_BUILD_SERVER=ON","-DCMAKE_BUILD_TYPE=Release"]
    run(args,stdout=out,stderr=sp.STDOUT,timeout=150)
    # Lower CPU priority; avoid build memory contention in a constrained worker.
    j=2
    try:
        cap=(Path("/sys/fs/cgroup/memory.max").read_text().strip());used=int(Path("/sys/fs/cgroup/memory.current").read_text().strip())
        if cap!="max" and int(cap)-used<7*2**30:j=1
    except (OSError,ValueError):j=1
    print("pinned source",pin,"compiling CUDA sm_86",j,"build jobs",flush=True)
    run(["nice","-n","15","cmake","--build",str(dest/"build"),"--target","llama-server","-j",str(j)],stdout=out,stderr=sp.STDOUT,timeout=2300)
binary=dest/"build/bin/llama-server";version=sp.check_output([str(binary),"--version"],text=True,stderr=sp.STDOUT,timeout=15)
import hashlib
rec={"sha":actual,"binary_sha256":hashlib.sha256(binary.read_bytes()).hexdigest(),"exe":str(binary),"configure":args,"version":version[-900:],"observed_unix":time.time()}
(O/"q4-build.json").write_text(json.dumps(rec,indent=2));print("Q4 runtime available",version[-330:],flush=True)
