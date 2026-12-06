"""Isolate a vLLM-compatible official Transformers dependency for Ministral. No patch to weights/library source."""
from pathlib import Path
import json,os,subprocess as sp,time,sys
from guest_run import read,serve,logical,sha
P=Path.cwd();O=P/"qbext05";cfg=read(O/"env-ready.json");root=Path(cfg["scratch"]);bin=root/"venv/bin"
assert Path("/dev/nvidiactl").exists() and sys.platform=="linux"
lib=root/"ministral-transformers-5.9.0";lib.mkdir(exist_ok=True)
sp.run([str(bin/"uv"),"pip","install","--target",str(lib),"--python",str(bin/"python"),"--no-deps","transformers==5.9.0"],check=True,timeout=180)
os.environ["PATH"]=str(bin)+":"+os.environ["PATH"];os.environ["PYTHONPATH"]=str(lib)+(os.pathsep+os.environ["PYTHONPATH"] if os.environ.get("PYTHONPATH") else "")
res=sp.check_output([str(bin/"python"),"-c","import transformers;from transformers.models.pixtral.modeling_pixtral import PixtralRotaryEmbedding;assert transformers.__version__=='5.9.0';print(transformers.__version__)"],text=True,timeout=65)
print("Ministral-only compatible official library",res,flush=True)
def ready():return (O/"bf16-first-end.json").is_file() and (O/"bf16-end.json").read_bytes()!=(O/"bf16-first-end.json").read_bytes()
until=time.monotonic()+5500
while not ready() and time.monotonic()<until:time.sleep(8)
assert ready(),"wait for original device owner timed out"
idx=next(a for a in read(P/"asset-index.json") if a["reader"]=="ministral" and a["format"]=="bf16")
start=time.monotonic();fail={}
cases=[logical(r,s,g) for r in read(P/"external-requests.json") for s in (False,True) for g in (False,True)];cases.sort(key=lambda x:sha([412,x["id"],x["arm"]]))
for suite,data in [("external",cases),("exit",read(P/"exit-requests.json"))]:
    try:serve(idx,data,cfg,start)
    except Exception as e:fail[suite]=str(e)[-1000:];print("Ministral isolated",suite,fail[suite],flush=True);break
(O/"ministral-recovery.json").write_text(json.dumps({"dependency":"transformers 5.9.0 only for Ministral","failed":fail,"end":time.time()},indent=2))
