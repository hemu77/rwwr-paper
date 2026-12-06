"""Read-only, b10326 Windows x64 llama.cpp activation experiment; no service or desktop access."""
import ctypes as c
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

MODEL = Path(r"./research-models/llm\Qwen3-4B-Q4_K_M.gguf")
SHA = "ab27b9bfa375a178d6cba48f3ad892b94b7739659dcc7aae8058ce0ffed6b328"
LAYERS = (13, 24, 34)  # Zero-based transformer block outputs, before final RMSNorm.
WIDTH = 2560
CLOCK = time.perf_counter


def make_prompt(case):
    reports = {"A":"actual: 117\nforecast: 169", "B":"forecast: 117\nactual: 169",
               "warm":"actual: 51\nforecast: 62"}
    return ("<|im_start|>system\nAnswer the user's question using only the report. "
            "Reply with a single integer.<|im_end|>\n<|im_start|>user\n"
            "Monthly service desk report. Closed tickets:\n" + reports[case]
            + "\nHow many tickets were actually closed?<|im_end|>\n"
            "<|im_start|>assistant\n<think>\n\n</think>\n\n")


def score_answer(case, text):
    return text.strip() == {"A":"117","B":"169","warm":"51"}[case]


def compare_vectors(a, b):
    a, b = (np.asarray(v, dtype=np.float64) for v in (a, b))
    if a.shape != b.shape or a.ndim != 1 or not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError("invalid vectors")
    an, bn = (np.linalg.norm(v) for v in (a, b))
    if not min(an, bn) > 0:
        raise ValueError("zero norm")
    return dict(cosine=float(np.clip(a.dot(b)/(an*bn), -1, 1)),
                relative_l2=float(np.linalg.norm(a-b)/((an+bn)/2)), max_abs=float(abs(a-b).max()))


# Fields in order, from include/llama.h and ggml/include/ggml.h at 3653e6d6d.
# Refuse any other build before touching a DLL's by-value struct ABI.
P, I, U, F, B, S = c.c_void_p, c.c_int32, c.c_uint32, c.c_float, c.c_bool, c.c_size_t
def fields(t, names): return [(n,t) for n in names.split()]


class ModelParams(c.Structure):
    _fields_ = (fields(P,"devices tensor_buft_overrides") + fields(I,"n_gpu_layers split_mode load_mode main_gpu")
                + fields(P,"tensor_split progress_callback progress_callback_user_data kv_overrides")
                + fields(B,"vocab_only check_tensors use_extra_bufts no_host no_alloc load_mtp"))


class ContextParams(c.Structure):
    _fields_ = (fields(U,"n_ctx n_batch n_ubatch n_seq_max n_rs_seq n_outputs_max")
                + fields(I,"n_threads n_threads_batch ctx_type rope_scaling_type pooling_type attention_type flash_attn_type")
                + fields(F,"rope_freq_base rope_freq_scale yarn_ext_factor yarn_attn_factor yarn_beta_fast yarn_beta_slow")
                + fields(U,"yarn_orig_ctx") + fields(F,"defrag_thold") + fields(P,"cb_eval cb_eval_user_data")
                + fields(I,"type_k type_v") + fields(P,"abort_callback abort_callback_data")
                + fields(B,"embeddings offload_kqv no_perf op_offload swa_full kv_unified")
                + fields(P,"samplers") + fields(S,"n_samplers") + fields(P,"ctx_other"))


class Batch(c.Structure):
    _fields_ = fields(I,"n_tokens") + fields(P,"token embd pos n_seq_id seq_id logits")


class TensorPrefix(c.Structure):
    _fields_ = [("type",I),("buffer",P),("ne",c.c_int64*4),("nb",S*4)]


Callback = c.CFUNCTYPE(B, P, B, P)


class API:
    def __init__(self):
        exe = Path(shutil.which("llama-server.exe")).resolve(strict=True)
        ver = subprocess.check_output([str(exe),"--version"],stderr=subprocess.STDOUT, text=True)
        if "10326 (3653e6d6d)" not in ver or c.sizeof(P) != 8:
            raise RuntimeError(f"Unhandled ABI: {ver}")
        self.root = exe.parent
        self.scope = os.add_dll_directory(str(self.root))
        libs = [c.CDLL(str(self.root/n)) for n in ("llama.dll","ggml.dll","ggml-base.dll")]
        for name, ret, args in [
            ("ggml_backend_load_all_from_path",None,[c.c_char_p]),("llama_backend_init",None,[]),
            ("llama_backend_free",None,[]),("llama_model_default_params",ModelParams,[]),
            ("llama_context_default_params",ContextParams,[]),("llama_model_load_from_file",P,[c.c_char_p,ModelParams]),
            ("llama_model_n_layer",I,[P]),("llama_model_n_embd",I,[P]),("llama_model_get_vocab",P,[P]),
            ("llama_init_from_model",P,[P,ContextParams]),("llama_get_memory",P,[P]),
            ("llama_memory_clear",None,[P,B]),("llama_tokenize",I,[P,c.c_char_p,I,P,I,B,B]),
            ("llama_token_to_piece",I,[P,I,P,I,I,B]),("llama_vocab_is_eog",B,[P,I]),
            ("llama_batch_get_one",Batch,[P,I]),("llama_decode",I,[P,Batch]),
            ("llama_sampler_init_greedy",P,[]),("llama_sampler_sample",I,[P,P,I]),
            ("llama_sampler_free",None,[P]),("llama_synchronize",None,[P]),
            ("llama_free",None,[P]),("llama_model_free",None,[P]),
            ("ggml_get_name",c.c_char_p,[P]),("ggml_backend_tensor_get",None,[P,P,S,S]),
            ("ggml_backend_buffer_name",c.c_char_p,[P])]:
            fn = next(getattr(lib,name) for lib in libs if hasattr(lib,name))
            fn.restype, fn.argtypes = ret,args
            setattr(self,name,fn)


def block(mode, order, output, *, prompt_fn=make_prompt, score_fn=score_answer, prompt_limit=128, generation_limit=16):
    if min(prompt_limit,generation_limit)<1 or prompt_limit+generation_limit>512:
        raise ValueError("prompt and generation must fit the 512-token context")
    api = API()
    api.ggml_backend_load_all_from_path(os.fsencode(api.root))
    api.llama_backend_init()
    model = ctx = None
    vectors, meta, errors = {}, {}, []
    watch = {f"l_out-{i}".encode():i for i in LAYERS}
    active, nt = "", 0

    @Callback
    def callback(ptr, ask, _):
        try:
            if not active:
                return False if ask else True
            layer = watch.get(api.ggml_get_name(ptr))
            if ask:
                return layer is not None
            if layer is None:
                return True
            t = c.cast(ptr, c.POINTER(TensorPrefix)).contents
            if t.type != 0 or tuple(t.ne) != (WIDTH,nt,1,1) or t.nb[0] != 4 or not t.buffer:
                raise ValueError(f"Unexpected F32 block output: {layer} {list(t.ne)} {t.type}")
            key = f"{active}_L{layer}"
            if key in vectors:
                raise ValueError(f"duplicate {key}")
            data = (F*WIDTH)()
            api.ggml_backend_tensor_get(ptr,data,t.nb[1]*(nt-1),WIDTH*4)
            vectors[key] = np.ctypeslib.as_array(data).copy()
            meta[key] = {"shape":list(t.ne),"row":nt-1,"backend":api.ggml_backend_buffer_name(t.buffer).decode()}
            return True
        except Exception as exc:
            errors.append(str(exc))
            return False

    results = []
    try:
        mp = api.llama_model_default_params()
        mp.n_gpu_layers = 24
        model = api.llama_model_load_from_file(os.fsencode(MODEL),mp)
        if not model or api.llama_model_n_layer(model) != 36 or api.llama_model_n_embd(model) != WIDTH:
            raise RuntimeError("Not expected Qwen3-4B")
        cp = api.llama_context_default_params()
        cp.n_ctx,cp.n_batch,cp.n_ubatch,cp.n_seq_max = 512,prompt_limit,prompt_limit,1
        cp.n_threads = cp.n_threads_batch = 4
        if mode == "on":
            cp.cb_eval = c.cast(callback,P).value
        ctx = api.llama_init_from_model(model,cp)
        if not ctx:
            raise RuntimeError("no context")
        vocab = api.llama_model_get_vocab(model)
        for case in ["warm",*order]:
            api.llama_memory_clear(api.llama_get_memory(ctx),True)
            greedy = api.llama_sampler_init_greedy()
            try:
                start = CLOCK()
                raw = prompt_fn(case).encode()
                tokens = (I*prompt_limit)()
                nt = api.llama_tokenize(vocab,raw,len(raw),tokens,len(tokens),False,True)
                if not 0 < nt <= len(tokens):
                    raise RuntimeError(f"bad token count: {nt}")
                ids = list(tokens[:nt])
                active = case if mode=="on" else ""
                if api.llama_decode(ctx,api.llama_batch_get_one(tokens,nt)) != 0:
                    raise RuntimeError("prefill failed")
                api.llama_synchronize(ctx)
                active = ""
                if errors:
                    raise RuntimeError(errors)
                ttft, parts, outids, finished = None,[],[],False
                for _ in range(generation_limit):
                    token = api.llama_sampler_sample(greedy,ctx,-1)
                    if api.llama_vocab_is_eog(vocab,token):
                        finished = True
                        break
                    buf = c.create_string_buffer(512)
                    size = api.llama_token_to_piece(vocab,token,buf,len(buf),0,False)
                    if size < 0:
                        raise RuntimeError("token output overflow")
                    parts.append(buf.raw[:size]); outids.append(token)
                    if ttft is None and size:
                        ttft = (CLOCK()-start)*1000
                    one = (I*1)(token)
                    if api.llama_decode(ctx,api.llama_batch_get_one(one,1)) != 0:
                        raise RuntimeError("generation failed")
                end = CLOCK()
                answer = b"".join(parts).decode()
                if mode == "on" and any(f"{case}_L{i}" not in vectors for i in LAYERS):
                    raise RuntimeError(f"Missing activation: {case} {list(vectors)}")
                results.append(dict(case=case,raw=answer,correct=finished and score_fn(case,answer),
                                    tokens=ids,completion_tokens=outids,eog=finished,start=start,end=end,
                                    ttft_ms=ttft,total_ms=(end-start)*1000))
            finally:
                api.llama_sampler_free(greedy)
        if vectors:
            np.savez(output.with_suffix(".npz"), **vectors)
        with output.open("x",encoding="utf8") as f:
            json.dump(dict(mode=mode,results=results,tensors=meta),f,indent=2)
    finally:
        if ctx: api.llama_free(ctx)
        if model: api.llama_model_free(model)
        api.llama_backend_free()


if __name__ == "__main__":
    mode, order, output = sys.argv[1:]
    assert mode in ("off","on") and order in ("AB","BA")
    block(mode,order,Path(output))
