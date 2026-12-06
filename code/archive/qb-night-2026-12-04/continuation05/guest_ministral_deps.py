"""Use matched official tokenizer wheel, only in the isolated Ministral directory."""
import sys,json,subprocess as sp
from pathlib import Path
p=Path.cwd();cfg=json.loads((p/"qbext05/env-ready.json").read_bytes());bin=Path(cfg["scratch"])/"venv/bin";lib=Path(cfg["scratch"])/"ministral-transformers-5.9.0"
assert sys.platform=="linux" and Path("/dev/nvidiactl").exists()
sp.run([str(bin/"uv"),"pip","install","--target",str(lib),"--python",str(bin/"python"),"--no-deps","tokenizers==0.22.2"],check=True,timeout=120)
import guest_ministral
