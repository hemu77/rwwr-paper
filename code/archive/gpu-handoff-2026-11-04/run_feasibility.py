"""Offline, forward-only Qwen3-4B feasibility replay. No tools or weights are written."""
import argparse
import hashlib
import importlib.metadata
import json
import os
import platform
import re
import statistics
import sys
import threading
import time
from pathlib import Path

MANIFEST_SHA = "f9d74d02fb401c783fd7f08a7a3c299c788f3c98e6855d2a79ffc27b52b45010"
# Explicit synthetic inventory, derived from the observed-state description, never the gold route.
INVENTORY = {
    "Personal session. Packing list selected; Dock Memo and Shift Memo pinned. No pending approval.": (True, 2),
    "Research session. Packing list selected; Dock Memo and Shift Memo pinned. No pending approval.": (True, 2),
    "Personal session. Owner preferences and this session's action log available. No pending approval.": (False, 0),
    "Personal session. No source selected or pinned; multiple windows, no pending approval.": (False, 0),
    "One current owner-selected receiving note; zero pins.": (True, 0),
    "Only two pinned sources: East Note and West Note.": (False, 2),
    "One selected units CSV, both year rows available.": (True, 0),
    "One selected note containing a handover line; no pins.": (True, 0),
}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def sha(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as source:
        for block in iter(lambda: source.read(8 * 1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def dump(path, data):
    with Path(path).open("x", encoding="utf-8") as out:
        json.dump(data, out, indent=2, allow_nan=False)


def files(model):
    """Only supported weight/tokenizer/config formats; hashes are not upstream provenance."""
    require(model.is_dir(), "Model must be a local directory")
    require(not (model / "adapter_config.json").exists(), "Adapters are outside this run")
    weights = sorted(model.glob("*.safetensors"))
    require(bool(weights), "A safetensors parent is required, not GGUF or pickle")
    config = json.loads((model / "config.json").read_text())
    require(config.get("model_type") == "qwen3" and config.get("num_hidden_layers") == 36
            and config.get("hidden_size") == 2560, "Expected original Qwen3-4B architecture")
    require(not config.get("quantization_config"), "This run requires the unquantized parent")
    selected = sorted(set(weights + list(model.glob("*.json")) + list(model.glob("*.txt"))
                          + list(model.glob("*.jinja")) + list(model.glob("*.model"))))
    return {p.name: sha(p) for p in selected}


def separate(model, path):
    model, path = model.resolve(), path.resolve()
    require(model != path and model not in path.parents, "Output must not be inside the checkpoint")


def verify(model, identity):
    require(identity.get("repository") == "Qwen/Qwen3-4B", "Wrong parent repository")
    require(bool(re.fullmatch("[0-9a-f]{40}", identity.get("revision", ""))), "Need an approved commit SHA")
    require(files(model) == identity["files"], "Checkpoint changed or differs from approved identity")


def manifest(path):
    require(sha(path) == MANIFEST_SHA, "Frozen replay manifest hash mismatch")
    data = json.loads(path.read_text(encoding="utf-8"))
    require(len(data["bank"]) == 68 and len(data["ids"]) == 136, "Incomplete experiment")
    require(set(data["prompts"]) == {"0", "1"}, "Both orders required")
    require(all(set(data["ids"]) == set(v) for v in data["prompts"].values()), "Prompt IDs differ")
    require(all(x["gold"] in data["menu"] for x in data["bank"].values()), "Invalid gold label")
    return data


def label(raw, ended, menu):
    value = raw.strip().lower().strip("`'\" .\n")
    return value if ended and value in menu else "INVALID"


def masks(prompt, target):
    require(bool(prompt) and bool(target), "Empty prompt or supervised target")
    return prompt + target, [-100] * len(prompt) + target


def guard(route, state):
    current, pins = INVENTORY[state]
    return "ask" if ((route in ("read", "delta") and not current) or (route == "compare" and pins != 2)) else route


def score(data, rows):
    by = {(r["tag"], r["order"]): r for r in rows}
    require(len(by) == len(rows), "Duplicate trial results")
    result = {"scheduled": 272, "recorded": len(rows), "complete": len(rows) == 272, "arms": {}}
    for arm in ("plain", "examples", "examples_source_gate"):
        source_arm = "examples" if arm == "examples_source_gate" else arm
        def chosen(k, order):
            value = by.get((k + ":" + source_arm, order), {}).get("label")
            return guard(value, data["bank"][k]["state"]) if arm == "examples_source_gate" else value
        per_family = {}
        for family in data["menu"]:
            cases = [k for k, v in data["bank"].items() if v["group"] == "main" and v["gold"] == family]
            per_family[family] = sum(all(chosen(k, order) == family for order in (0, 1)) for k in cases)
        complete = [r for r in rows if r["tag"].endswith(":" + source_arm)]
        result["arms"][arm] = {"robust_core": sum(per_family.values()), "denominator": 60,
                              "families": per_family, "recorded_calls": len(complete),
                              "paired_complete_core": sum(all((k+":"+source_arm, o) in by for o in (0, 1))
                                                          for k, v in data["bank"].items() if v["group"] == "main"),
                              "robust_context": sum(all(chosen(k, o) == v["gold"] for o in (0, 1))
                                                    for k, v in data["bank"].items() if v["group"] == "context"),
                              "both_states_both_orders": sum(all(chosen(f"p{i}{s}", o) == data["bank"][f"p{i}{s}"]["gold"]
                                                                for s in ("a", "b") for o in (0, 1)) for i in range(4)),
                              "scope": "source-rule replay, no extra inference" if arm == "examples_source_gate" else "model"}
        for key in ("first_token_ms", "total_ms"):
            values = sorted(r[key] for r in complete)
            result["arms"][arm][key] = ({"median": statistics.median(values),
                                         "p95_nearest_rank": values[max(0, (95 * len(values) + 99)//100 - 1)]}
                                        if values and arm != "examples_source_gate" else None)
    persistent = []
    for k, case in data["bank"].items():
        values = [by.get((k + ":" + a, o), {}).get("label") for a in ("plain", "examples") for o in (0, 1)]
        if case["group"] == "main" and case["gold"] != "ask" and None not in values:
            if len(set(values)) == 1 and values[0] not in (case["gold"], "INVALID"):
                persistent.append(k)
    result["persistent_wrong_eligible_ids"] = persistent
    result["training_gate"] = "NOT DECIDED: diagnostic cases are disclosed; review causes and fresh data"
    return result


def run(args):
    # These flags stop Hugging Face downloads; the lab should also restrict network egress.
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1",
                      TOKENIZERS_PARALLELISM="false", WANDB_DISABLED="true")
    sys.dont_write_bytecode = True
    separate(args.model, args.out)
    require(not args.out.exists(), "Choose a new result directory; previous evidence is never overwritten")
    require(1 <= args.minutes <= 100, "Worker budget must be 1–100 minutes")
    started = time.monotonic()
    deadline = started + args.minutes * 60
    data = manifest(args.manifest)
    identity = json.loads(args.identity.read_text(encoding="utf-8"))
    verify(args.model, identity)
    args.out.mkdir(parents=True)
    rows = []
    sampler_stop = threading.Event()
    sampler = None
    samples = []
    sample_errors = []
    status = {"state": "incomplete", "weight_updates": 0, "mode": "inference_only"}
    dump(args.out / "identity.json", identity)
    try:
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        require(torch.cuda.is_available() and torch.cuda.device_count() == 1,
                "Expose exactly one authorized CUDA GPU")
        require(torch.cuda.is_bf16_supported(), "BF16 unsupported; stop instead of silently changing dtype")
        free, total = torch.cuda.mem_get_info()
        require(total >= 22 * 1024**3 and free >= 20 * 1024**3, "24 GB-class GPU needs 20 GiB free")
        torch.manual_seed(412061)
        env = {"python": sys.version, "platform": platform.platform(),
               "packages": {p: importlib.metadata.version(p) for p in ("torch", "transformers", "safetensors")},
               "cuda_build": torch.version.cuda, "gpu": torch.cuda.get_device_name(),
               "idle_free_bytes": free, "device_total_bytes": total, "dtype": "bfloat16",
               "manifest_sha256": MANIFEST_SHA, "runner_sha256": sha(Path(__file__)),
               "attention": "sdpa", "cpu_offload": False, "microbatch": 1,
               "warmup_calls": 1, "max_new_tokens": 16, "decoding": "greedy; historical comparability",
               "prompt_format": "literal frozen Qwen no-thinking template; not regenerated"}
        dump(args.out / "environment.json", env)

        def sample_memory():
            while not sampler_stop.is_set():
                try:
                    available, capacity = torch.cuda.mem_get_info(0)
                    samples.append({"elapsed": time.monotonic()-started, "used_bytes": capacity-available})
                except Exception as exc:
                    sample_errors.append(type(exc).__name__)
                    return
                sampler_stop.wait(0.2)

        sampler = threading.Thread(target=sample_memory, daemon=True)
        sampler.start()
        tok = AutoTokenizer.from_pretrained(args.model, local_files_only=True, trust_remote_code=False)
        load_start = time.monotonic()
        model = AutoModelForCausalLM.from_pretrained(
            args.model, local_files_only=True, trust_remote_code=False, use_safetensors=True,
            torch_dtype=torch.bfloat16, attn_implementation="sdpa").to("cuda").eval()
        for param in model.parameters():
            param.requires_grad_(False)
        torch.cuda.synchronize()
        status["load_seconds"] = time.monotonic() - load_start
        eos = model.generation_config.eos_token_id
        ends = set(eos if isinstance(eos, list) else [eos])
        require(tok.eos_token_id in ends, "Tokenizer/model end tokens disagree")

        def check():
            require(time.monotonic() < deadline, "Worker deadline reached")
            require(torch.cuda.mem_get_info()[0] >= 2 * 1024**3, "Less than 2 GiB free: stop")

        def memory():
            return {"allocated_peak_bytes": torch.cuda.max_memory_allocated(),
                    "reserved_peak_bytes": torch.cuda.max_memory_reserved(),
                    "free_device_bytes_after": torch.cuda.mem_get_info()[0]}

        def generate(prompt):
            check()
            ids = tok(prompt, add_special_tokens=False, return_tensors="pt").input_ids.to("cuda")
            require(ids.shape[1] + 16 <= 512, "Prompt would truncate evidence; no silent truncation")
            torch.cuda.reset_peak_memory_stats()
            torch.cuda.synchronize()
            start = time.perf_counter()
            cache, output, first = None, [], None
            with torch.inference_mode():
                for _ in range(16):
                    check()
                    value = model(input_ids=ids, past_key_values=cache, use_cache=True, logits_to_keep=1)
                    require(bool(torch.isfinite(value.logits).all()), "Nonfinite logits")
                    token = int(value.logits[0, -1].argmax())
                    cache = value.past_key_values
                    torch.cuda.synchronize()
                    if first is None:
                        first = time.perf_counter()
                    output.append(token)
                    if token in ends:
                        break
                    ids = torch.tensor([[token]], device="cuda")
            torch.cuda.synchronize()
            finished = time.perf_counter()
            ended = output[-1] in ends
            raw = tok.decode(output, skip_special_tokens=True)
            return {"raw": raw, "ended": ended, "label": label(raw, ended, data["menu"]),
                    "prompt_tokens": len(tok.encode(prompt, add_special_tokens=False)),
                    "output_tokens_including_eos": len(output),
                    "first_token_ms": (first-start)*1000, "total_ms": (finished-start)*1000,
                    "decode_ms_after_first_token": (finished-first)*1000, **memory()}

        with (args.out / "decisions.jsonl").open("x", encoding="utf-8") as log:
            status["active_stage"] = "warmup"
            warm = generate(data["prompts"]["0"][data["ids"][0]])
            dump(args.out / "warmup.json", warm)
            for order in (0, 1):
                for tag in (data["ids"] if order == 0 else list(reversed(data["ids"]))):
                    status["active_stage"] = {"stage": "selector", "tag": tag, "order": order}
                    row = dict(tag=tag, order=order, **generate(data["prompts"][str(order)][tag]))
                    rows.append(row)
                    log.write(json.dumps(row, allow_nan=False) + "\n")
                    log.flush()
            # Check masking only: teacher-forced forward losses, no gradient or optimizer.
            # Synthetic filler profiles allocation at three lengths, not long-document accuracy.
            with (args.out / "forward_profile.jsonl").open("x", encoding="utf-8") as profile:
                prompt = tok.encode(data["prompts"]["0"]["n24:examples"], add_special_tokens=False)
                target = tok.encode("history", add_special_tokens=False) + [tok.eos_token_id]
                for length in (512, 1024, 2048):
                    status["active_stage"] = {"stage": "forward_profile", "length": length}
                    require(len(prompt) + len(target) <= length, "Evidence exceeds profiled length")
                    filler = tok.encode(" observation", add_special_tokens=False)[0]
                    padded = [filler] * (length - len(prompt) - len(target)) + prompt
                    tokens, labels = masks(padded, target)
                    require(len(tokens) == length and sum(v != -100 for v in labels) == len(target),
                            "Bad assistant-target mask")
                    x = torch.tensor([tokens], device="cuda")
                    y = torch.tensor([labels], device="cuda")
                    for repeat in range(6):
                        check()
                        torch.cuda.reset_peak_memory_stats()
                        torch.cuda.synchronize()
                        start = time.perf_counter()
                        with torch.inference_mode():
                            value = model(input_ids=x, labels=y, use_cache=False)
                        torch.cuda.synchronize()
                        elapsed = time.perf_counter() - start
                        require(bool(torch.isfinite(value.loss)), "Nonfinite forward loss")
                        profile.write(json.dumps({"sequence": length, "repeat": repeat, "warmup": repeat == 0,
                            "loss": float(value.loss), "forward_seconds": elapsed,
                            "forwarded_tokens_per_second": length/elapsed, "supervised_tokens": len(target),
                            "scope": "forward-only artificial length stress; NOT training throughput",
                            **memory()}, allow_nan=False) + "\n")
                        profile.flush()
                        del value
                    del x, y
            require(all(p.grad is None and not p.requires_grad for p in model.parameters()), "Unexpected gradient")
        status["state"] = "complete"
    except Exception as exc:
        status["failure"] = type(exc).__name__ + ": " + str(exc)[:600]
        raise
    finally:
        sampler_stop.set()
        if sampler is not None:
            sampler.join(timeout=1)
        dump(args.out / "device_memory.json", {
            "samples": samples, "errors": sample_errors,
            "sampled_device_peak_bytes": max((v["used_bytes"] for v in samples), default=None),
            "scope": "device capacity minus available CUDA memory, sampled at ~200ms; includes other processes",
        })
        if sys.platform == "linux":
            import resource
            status["process_peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        try:
            verify(args.model, identity)
            status["checkpoint_files_unchanged"] = True
        except Exception as exc:
            status["checkpoint_files_unchanged"] = False
            status["verification_error"] = str(exc)[:500]
        status["elapsed_seconds"] = time.monotonic() - started
        dump(args.out / "status.json", status)
        dump(args.out / "scores.json", score(data, rows))
    require(status["checkpoint_files_unchanged"], "Post-run checkpoint identity verification failed")
    print(json.dumps(status, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="command", required=True)
    freeze = subs.add_parser("freeze", help="Record a researcher's approved local parent, without loading it")
    freeze.add_argument("--model", type=Path, required=True)
    freeze.add_argument("--revision", required=True, help="Upstream full commit verified by the researcher")
    freeze.add_argument("--out", type=Path, required=True)
    replay = subs.add_parser("run", help="Forward-only offline replay; never changes model files")
    replay.add_argument("--model", type=Path, required=True)
    replay.add_argument("--identity", type=Path, required=True)
    replay.add_argument("--manifest", type=Path, default=Path(__file__).with_name("manifest.json"))
    replay.add_argument("--out", type=Path, required=True)
    replay.add_argument("--minutes", type=int, default=90)
    args = parser.parse_args()
    if args.command == "freeze":
        separate(args.model, args.out)
        require(bool(re.fullmatch("[0-9a-f]{40}", args.revision)), "Use an approved 40-character upstream SHA")
        dump(args.out, {"repository": "Qwen/Qwen3-4B", "revision": args.revision,
                        "provenance": "researcher-attested; file hashes alone do not establish upstream lineage",
                        "files": files(args.model)})
    else:
        run(args)


if __name__ == "__main__":
    main()
