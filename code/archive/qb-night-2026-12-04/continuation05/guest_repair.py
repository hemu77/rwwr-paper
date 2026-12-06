"""Guest-only vLLM executable-path repair; deployed weights, prompts and scoring unchanged."""
import os,shutil,subprocess as sp,time,sys,json
from pathlib import Path
P=Path.cwd();O=P/"qbext05"
cfg=json.loads((O/"env-ready.json").read_bytes()); root=Path(cfg["scratch"])
assert sys.platform=="linux" and Path("/dev/nvidiactl").exists() and root.is_dir()
bin=root/"venv/bin";os.environ["PATH"]=str(bin)+os.pathsep+os.environ["PATH"]
if not shutil.which("ninja"):
    sp.run([str(bin/"uv"),"pip","install","--python",str(bin/"python"),"ninja==1.11.1.4"],check=True,timeout=95)
print("NINJA",sp.check_output(["ninja","--version"],text=True).strip(),"nvcc",shutil.which("nvcc"),"c++",shutil.which("c++"),flush=True)
# Never run two servers simultaneously. Wait for the initial diagnostic pass to finish before resuming.
deadline=time.monotonic()+650
while not (O/"bf16-end.json").exists() and time.monotonic()<deadline:time.sleep(5)
assert (O/"bf16-end.json").exists(),"previous worker still owns the device"
first=O/"bf16-first-end.json"
if not first.exists():
    with first.open("xb") as f:f.write((O/"bf16-end.json").read_bytes())
import guest_run
guest_run.main()
