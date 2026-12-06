"""Pin optional hub integration to the range declared by Transformers 5.9, without downloading model code."""
import sys,json,os,subprocess as sp
from pathlib import Path
p=Path.cwd();cfg=json.loads((p/"qbext05/env-ready.json").read_bytes());bin=Path(cfg["scratch"])/"venv/bin";lib=Path(cfg["scratch"])/"ministral-transformers-5.9.0"
assert sys.platform=="linux" and Path("/dev/nvidiactl").exists()
sp.run([str(bin/"uv"),"pip","install","--target",str(lib),"--python",str(bin/"python"),"--no-deps","kernels>=0.12,<0.13"],check=True,timeout=120)
os.environ.update(USE_HUB_KERNELS="NO",HF_HUB_OFFLINE="1",DO_NOT_TRACK="1")
import guest_ministral
