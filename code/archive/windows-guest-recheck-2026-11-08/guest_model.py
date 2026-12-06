"""Guest-only parallel range download; never accept an unverified GGUF."""
import concurrent.futures as cf
import hashlib
import os
import time
import urllib.request as ur
from pathlib import Path

assert os.name == "nt" and os.environ.get("RUNNER_ENVIRONMENT") == "github-hosted"
dst = Path(os.environ["RUNNER_TEMP"]) / "Qwen3-4B-Q4_K_M.gguf"
url = "https://huggingface.co/ggml-org/Qwen3-4B-GGUF/resolve/main/Qwen3-4B-Q4_K_M.gguf"
size, chunk = 2497280640, 16 * 1024**2
with dst.open("xb") as out:
    out.truncate(size)

def part(a):
    b = min(a + chunk, size) - 1
    for attempt in range(3):
        try:
            req = ur.Request(f"{url}?download=true&slice={a}-{b}&try={attempt}",
                             headers={"Range": f"bytes={a}-{b}", "Accept-Encoding": "identity"})
            with ur.urlopen(req, timeout=55) as resp, dst.open("r+b") as out:
                assert resp.status == 206 and resp.headers["Content-Range"] == f"bytes {a}-{b}/{size}"
                out.seek(a)
                left = b - a + 1
                while left:
                    data = resp.read(min(left, 1024**2))
                    if not data: raise EOFError("short range")
                    out.write(data)
                    left -= len(data)
                return b-a+1
        except Exception:
            if attempt == 2: raise
            time.sleep(attempt+1)

with cf.ThreadPoolExecutor(max_workers=12) as pool:
    total = 0
    for count, n in enumerate(pool.map(part, range(0, size, chunk)), 1):
        total += n
        if count % 20 == 0: print("Verified range boundaries:", total, flush=True)
with dst.open("rb") as f:
    sha = hashlib.file_digest(f, "sha256").hexdigest()
assert total == size and sha == "ab27b9bfa375a178d6cba48f3ad892b94b7739659dcc7aae8058ce0ffed6b328"
print("Stock GGUF verified", total, sha, flush=True)
