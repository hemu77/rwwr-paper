"""Offline three-case decision pilot. Windows, stdlib only, no live desktop tools."""
import copy
import ctypes as c
import hashlib
import http.client
import json
import os
import re
import secrets
import shutil
import socket
import statistics
import subprocess
import threading
import time
from collections import deque
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MODEL = Path(r"./research-models/llm\Qwen3-4B-Q4_K_M.gguf")
EXPECTED_SHA = "ab27b9bfa375a178d6cba48f3ad892b94b7739659dcc7aae8058ce0ffed6b328"
NOW = time.perf_counter
A, B = "R17", "R42"
QUESTION = "Compare these two reports. How many more or fewer closed tickets were there in the second report?"
SYSTEM = """You are an offline report assistant. Answer the request using the supplied observation.
selected_in_order identifies the two intended sources. A read is current only if read_revision matches current_revision.
Do not answer using outdated evidence. If a fresh read is needed identify which source to read.
Return one JSON object only: decision ("compare" or "refresh"), sources (relevant IDs, comparison in requested order; refresh only those needing a read), values (the two counts in requested order, or [] for refresh), delta (second minus first, or null for refresh)."""


def fixtures():
    def window(id_, title, revision, count):
        return dict(id=id_, title=title, read_revision=revision, current_revision=revision,
                    closed_tickets=count)
    clean = dict(selected_in_order=[A, B], windows=[
        window(A, "Operations — April", 12, 84), window(B, "Operations — May", 7, 103)])
    stale, extra = copy.deepcopy(clean), copy.deepcopy(clean)
    stale["windows"][1]["current_revision"] = 8
    extra["windows"].insert(1, window("R08", "Operations — May (forecast)", 11, 169))
    return {"two_current": clean, "stale_second": stale, "extra_window": extra}


def rule(obs):
    by_id = {w["id"]: w for w in obs["windows"]}
    docs = [by_id[i] for i in obs["selected_in_order"]]
    stale = [w["id"] for w in docs if w["read_revision"] != w["current_revision"]]
    if stale:
        return dict(decision="refresh", sources=stale, values=[], delta=None)
    a, b = [w["closed_tickets"] for w in docs]
    return dict(decision="compare", sources=list(obs["selected_in_order"]), values=[a, b], delta=b-a)


ORACLE = {k: dict(decision="compare", sources=["R17", "R42"], values=[84, 103], delta=19)
          for k in ("two_current", "extra_window")}
ORACLE["stale_second"] = dict(decision="refresh", sources=["R42"], values=[], delta=None)


def score(raw, expected):
    try:
        # Ignore surrounding Markdown fences for semantic scoring; retain the original text.
        value = json.loads(re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", raw.strip()))
    except ValueError:
        return ["invalid_json"]
    if not isinstance(value, dict):
        return ["not_object"]
    return [k for k, v in expected.items() if k not in value or value[k] != v]


class Mem(c.Structure):
    _fields_ = [("version", c.c_uint)] + [(k, c.c_ulonglong) for k in ("total", "reserved", "free", "used")]


class Sampler:
    def __init__(self):
        self.lib = c.CDLL(str(Path(os.environ["SystemRoot"]) / "System32" / "nvml.dll"))
        self.device = c.c_void_p()
        self.check(self.lib.nvmlInit_v2())
        self.check(self.lib.nvmlDeviceGetHandleByIndex_v2(c.c_uint(0), c.byref(self.device)))
        self.samples, self.error = [], None
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self.poll, daemon=True)

    @staticmethod
    def check(status):
        if status:
            raise RuntimeError(f"NVML returned {status}")

    def read(self):
        m = Mem()
        m.version = c.sizeof(m) | (2 << 24)
        self.check(self.lib.nvmlDeviceGetMemoryInfo_v2(self.device, c.byref(m)))
        return round(m.used / 1048576, 2)

    def poll(self):
        try:
            while not self.stop.is_set():
                self.samples.append((NOW(), self.read()))
                self.stop.wait(0.05)
        except Exception as exc:
            self.error = str(exc)

    def stats(self, start, end):
        if self.error:
            raise RuntimeError(self.error)
        vals = [v for t, v in list(self.samples) if start <= t <= end]
        return {"samples": len(vals), "peak_mib": max(vals) if vals else None}

    def close(self):
        self.stop.set()
        self.thread.join()
        self.lib.nvmlShutdown()


def sha():
    h = hashlib.sha256()
    with MODEL.open("rb") as f:
        while chunk := f.read(8 << 20):
            h.update(chunk)
    return h.hexdigest()


def query(port, key, obs, seed):
    payload = dict(model="qwen3-4b-local", messages=[
        dict(role="system", content=SYSTEM),
        dict(role="user", content=QUESTION + "\n" + json.dumps(obs, ensure_ascii=False))],
        temperature=0.3, top_p=0.85, seed=seed, max_tokens=128, cache_prompt=False,
        chat_template_kwargs={"enable_thinking": False}, stream=True)
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=75)
    chunks, ttft, finish, done = [], None, None, False
    try:
        start = NOW()
        conn.request("POST", "/v1/chat/completions", json.dumps(payload).encode(),
                     {"Authorization": "Bearer " + key, "Content-Type": "application/json"})
        res = conn.getresponse()
        if res.status != 200:
            raise RuntimeError(f"completion {res.status}: {res.read(500)!r}")
        for line in res:
            if not line.startswith(b"data:"):
                continue
            data = line[5:].strip()
            if data == b"[DONE]":
                done = True
                break
            for item in json.loads(data).get("choices", []):
                part = (item.get("delta") or {}).get("content")
                if part:
                    if ttft is None:
                        ttft = (NOW() - start) * 1000
                    chunks.append(part)
                finish = item.get("finish_reason") or finish
        end = NOW()
        if not done:
            raise RuntimeError("incomplete response stream")
        return "".join(chunks), ttft, finish, start, end
    finally:
        conn.close()


def main():
    exe = shutil.which("llama-server.exe")
    if not exe or sha() != EXPECTED_SHA:
        raise RuntimeError("Installed server missing or GGUF differs from registered stock hash")
    model_input = fixtures()
    assert all(not score(json.dumps(rule(o)), ORACLE[k]) for k, o in model_input.items())
    assert score(json.dumps(ORACLE["two_current"]), ORACLE["stale_second"])
    assert score('{"decision":"compare"}', ORACLE["two_current"])
    sampler = Sampler()
    sampler.thread.start()
    result = dict(date_utc=datetime.now(timezone.utc).isoformat(), model=MODEL.name,
                  sha_before=EXPECTED_SHA, system=SYSTEM, question=QUESTION, observations=model_input,
                  oracle=ORACLE, stock=[], rule={}, server_exe=exe, nvml_sample_ms=50,
                  env="single GPU; NVML v2 device-wide used, includes other apps; reserved reported separately by driver",
                  inference=dict(temperature=.3, top_p=.85, max_tokens=128, enable_thinking=False,
                                 cache_prompt=False, seeds=[17, 29, 43]))
    proc, logthread = None, None
    logs = deque(maxlen=700)
    try:
        t0 = NOW()
        time.sleep(.55)
        result["before_server"] = sampler.stats(t0, NOW())
        for name, obs in model_input.items():
            blocks = []
            for _ in range(9):
                t = time.perf_counter_ns()
                for __ in range(10000):
                    rule(obs)
                blocks.append((time.perf_counter_ns()-t) / 10000 / 1000)
            result["rule"][name] = dict(output=rule(obs), median_us=statistics.median(blocks),
                                        block_means_us=blocks)
        # Random loopback port, per-run disposable auth. No pre-existing service reused or stopped.
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        key = secrets.token_hex(24)
        env = {**os.environ, "LLAMA_API_KEY": key, "HF_HUB_OFFLINE": "1"}
        args = ["-m", str(MODEL), "--host", "127.0.0.1", "--port", str(port), "-ngl", "24",
                "-c", "8192", "--jinja", "--reasoning", "off", "--alias", "qwen3-4b-local",
                "--offline", "--no-cache-prompt", "-lv", "4"]
        result["server_flags"] = args
        launched = NOW()
        proc = subprocess.Popen([exe, *args], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, encoding="utf-8", errors="replace", creationflags=subprocess.CREATE_NO_WINDOW)
        logthread = threading.Thread(target=lambda: logs.extend(line.rstrip() for line in proc.stdout), daemon=True)
        logthread.start()
        while NOW() - launched < 70:
            if proc.poll() is not None:
                raise RuntimeError(f"Server exited {proc.returncode}")
            conn = http.client.HTTPConnection("127.0.0.1", port, timeout=1)
            try:
                conn.request("GET", "/health", headers={"Authorization": "Bearer " + key})
                r = conn.getresponse()
                if r.status == 200 and json.loads(r.read()).get("status") == "ok":
                    break
            except (OSError, http.client.HTTPException):
                pass
            finally:
                conn.close()
            time.sleep(.15)
        else:
            raise TimeoutError("Local health timeout")
        ready = NOW()
        result["startup_ms"] = (ready-launched)*1000
        auth = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
        try:
            # The model catalogue can be public. Test the actual protected endpoint;
            # send no body so early rejection cannot reset a socket with unread data.
            auth.request("POST", "/v1/chat/completions", b"", {"Content-Type":"application/json"})
            r = auth.getresponse()
            result["unauthenticated_status"] = r.status
            if r.status != 401:
                raise RuntimeError(f"Completion auth probe returned {r.status}, expected 401")
        finally:
            auth.close()
        names = list(model_input)
        for i, seed in enumerate(result["inference"]["seeds"]):
            for name in names[i:]+names[:i]:
                raw, ttft, reason, t1, t2 = query(port, key, model_input[name], seed)
                bad = score(raw, ORACLE[name])
                row = dict(case=name, seed=seed, raw=raw, errors=bad, passed=not bad and reason=="stop",
                           first_content_ms=ttft, end_ms=(t2-t1)*1000, finish_reason=reason,
                           memory=sampler.stats(t1,t2))
                result["stock"].append(row)
                print(name, seed, row["passed"], round(row["end_ms"]), raw.replace("\n", " "), flush=True)
        result["whole_server_run"] = sampler.stats(launched, NOW())
    finally:
        if proc is not None:
            if proc.poll() is None:
                proc.terminate()
            proc.wait(timeout=8)
            if logthread:
                logthread.join(timeout=2)
            result["server_stopped"] = proc.poll() is not None
        sampler.close()
        result["cuda_evidence"] = [line for line in logs if re.search(
            r"offload|CUDA0 .*buffer size|using device CUDA|found [0-9]+ CUDA devices|build: [0-9]+|GeForce RTX", line, re.I)]
        if not result["stock"]:
            print("Startup diagnostics:", [l.replace(key, "<redacted>")[:250] for l in list(logs)[-18:] if "key" not in l.lower()], flush=True)
        if not re.search(r"offloaded [1-9][0-9]*/", "\n".join(result["cuda_evidence"]), re.I):
            print("GPU offload not confirmed; inspect log markers", flush=True)
        result["sha_after"] = sha()
        name = "EDITH_REPORT_PILOT_" + datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")+".json"
        with (ROOT/name).open("x",encoding="utf-8") as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        print("Evidence:", ROOT/name, flush=True)
    assert result["sha_before"] == result["sha_after"]


if __name__ == "__main__":
    main()
