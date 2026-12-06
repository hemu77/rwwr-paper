"""Final-prompt-token block influence, on calibration prompts only. Production GGUF is read-only."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "actual_forecast_probe"))
import probe

CASES = {
    "warm":"What is 5 + 2?",
    "a":"Workshop report. Actual: 179. Forecast: 216. Give the actual.",
    "b":"Workshop report. Actual: 216. Forecast: 179. Give the forecast.",
    "c":"List: previous 431, proposed 448, confirmed 419. What was confirmed?",
    "d":"Coastal report: Actual unavailable. Forecast 781. What is the actual?",
    "e":"Headings: Plan | Done. Values: 395 | 382. What is the done count?",
    "f":"An approval expired yesterday. Is the operation currently authorized?",
    "g":"The receipt field executed contains the string false. Is execution verified?",
    "h":"Report A names 731 cases. B has 713. Which number belongs to B?",
}
SHA = "ab27b9bfa375a178d6cba48f3ad892b94b7739659dcc7aae8058ce0ffed6b328"

def prompt(k):
    return "<|im_start|>system\nUse only the supplied evidence. Answer briefly.<|im_end|>\n<|im_start|>user\n"+CASES[k]+"<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"

if __name__ == "__main__":
    with probe.MODEL.open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == SHA
    probe.LAYERS = tuple(range(35))  # Last block has a model-output gather. Edges not eligible for removal.
    keys = [k for k in CASES if k != "warm"]
    probe.block("on",keys,HERE/"calibration.json",prompt_fn=prompt,score_fn=lambda k,v:False,generation_limit=1)
    z=np.load(HERE/"calibration.npz")
    influence={i:float(np.mean([1-probe.compare_vectors(z[f"{k}_L{i-1}"],z[f"{k}_L{i}"])["cosine"] for k in keys])) for i in range(1,35)}
    target=min(range(4,32),key=lambda i:(influence[i],i))
    rec=dict(metric="mean 1-cosine, final prefill token only",eligible=[4,31],target=target,control=24 if target!=24 else 13,
             n=len(keys),score=influence,model_sha256=SHA)
    with (HERE/"selection.json").open("x") as f: json.dump(rec,f,indent=2)
    print("selected",target,"control",rec["control"],"BI",influence[target])
