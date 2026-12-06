"""Run the checkout's offline suite with a new isolated runtime and pytest temp root."""
import json
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

repo = Path(sys.argv[1]).resolve(strict=True)
exe = repo / ".venv/Scripts/python.exe"
assert exe.is_file() and (repo / "tests/edith/conftest.py").is_file()
root = Path(tempfile.mkdtemp(prefix="validation-", dir=Path(__file__).parent))
tmp = root / "tmp"
tmp.mkdir()
env = {**os.environ, "EDITH_HOME": str(root / "home"), "TEMP": str(tmp), "TMP": str(tmp),
       "TRANSFORMERS_OFFLINE": "1", "HF_HUB_OFFLINE": "1", "UV_OFFLINE": "1",
       "PYTHONDONTWRITEBYTECODE": "1", "PYTHONPATH": str(repo / "src"), "PYTHONIOENCODING": "utf-8"}
env.pop("EDITH_DEMO", None)
cmd = [str(exe), "-B", "-m", "pytest", "tests/edith", "-q", "-m", "not live",
       "-p", "no:cacheprovider", "--basetemp", str(root / "pytest")]
print(root, flush=True)
start = time.perf_counter()
with (root / "pytest.log").open("xb") as log:
    status = subprocess.run(cmd, cwd=repo, env=env, stdout=log, stderr=subprocess.STDOUT).returncode
summary = {"exit": status, "seconds": round(time.perf_counter()-start, 2), "command": cmd[1:],
           "summary": (root / "pytest.log").read_text(encoding="utf8", errors="replace").strip().splitlines()[-1]}
(root / "result.json").write_text(json.dumps(summary, indent=2), encoding="utf8")
print(summary, flush=True)
sys.exit(status)
