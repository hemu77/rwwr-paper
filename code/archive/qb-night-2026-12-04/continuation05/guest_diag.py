from pathlib import Path
import re
for p in sorted(Path("qbext05").glob("*-server.log")):
    print(p.name)
    for s in p.read_text(errors="replace").splitlines():
        if re.search(r"ValueError:|ImportError:|NotImplementedError:|OutOfMemoryError:|AssertionError:|no kernel|insufficient|Unsupported|not support|CUDA error:|MemoryError:|RuntimeError:",s,re.I) and "Engine core initialization failed" not in s:
            print(s[-800:])
