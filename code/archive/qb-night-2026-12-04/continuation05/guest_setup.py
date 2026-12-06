"""Run only inside the authorized CyVerse Jupyter guest, not on the laptop."""
import subprocess as sp,sys,tempfile,shutil,json,time,hashlib,os
from pathlib import Path
def run():
    assert sys.platform=="linux" and Path("/dev/nvidiactl").exists(),"only CyVerse NVIDIA guest"
    pwd=Path.cwd();out=pwd/"qbext05";out.mkdir(exist_ok=True);scratch=Path(tempfile.mkdtemp(prefix="qbext05-"))
    gpu=sp.check_output(["nvidia-smi","--query-gpu=name,memory.total,compute_cap,driver_version","--format=csv,noheader"],text=True).strip()
    assert gpu.count("\n")==0 and "A16" in gpu and shutil.disk_usage(scratch).free>42*2**30,(gpu,shutil.disk_usage(scratch))
    cfg={"gpu":gpu,"scratch":str(scratch),"started":time.time(),"python":sys.version,"image":"cuda13-1027-ollama-tensorflow-inputs","vllm_pin":"0.25.1"}
    with (out/"env-start.json").open("x") as f:json.dump(cfg,f,indent=2)
    print("AUTHORIZED GUEST",gpu,"scratch GiB",shutil.disk_usage(scratch).free//2**30,flush=True)
    p=scratch/"venv";sp.run([sys.executable,"-m","venv",str(p)],check=True,timeout=120)
    py=str(p/"bin/python");env=dict(os.environ,PIP_NO_CACHE_DIR="1",UV_NO_CACHE="1",UV_LINK_MODE="copy",TMPDIR=str(scratch))
    # Install only into this disposable environment. No user HF tokens or private repositories.
    sp.run([py,"-m","pip","install","--disable-pip-version-check","--quiet","uv==0.9.5"],check=True,timeout=240,env=env)
    with (out/"provision.log").open("x") as log:
        proc=sp.Popen([str(p/"bin/uv"),"pip","install","--python",py,"--index-url","https://pypi.org/simple","vllm==0.25.1"],stdout=log,stderr=sp.STDOUT,env=env)
        try:
            start=time.monotonic()
            while proc.poll() is None:
                if time.monotonic()-start>850:raise TimeoutError("bounded provision")
                time.sleep(12);print("Provision elapsed",round(time.monotonic()-start),"seconds",flush=True)
            if proc.returncode:raise RuntimeError("vLLM install failed: "+(out/"provision.log").read_text(errors="replace")[-2000:])
        finally:
            if proc.poll() is None:proc.terminate();proc.wait(timeout=20)
    v=sp.check_output([py,"-c","import vllm,torch,json; assert torch.cuda.is_available() and torch.cuda.is_bf16_supported();print(json.dumps([vllm.__version__,torch.__version__,torch.cuda.get_device_name()]))"],text=True,env=env,timeout=120)
    cfg["observed_vllm_torch_gpu"]=json.loads(v.strip().splitlines()[-1]);assert cfg["observed_vllm_torch_gpu"][0]=="0.25.1"
    with (out/"env-ready.json").open("x") as f:json.dump(cfg,f,indent=2)
    print("RUNTIME READY",v,flush=True)
if __name__=="__main__":run()
