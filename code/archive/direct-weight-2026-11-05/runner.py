"""Local GPU forward passes only; reuse the previously ABI-pinned llama.cpp binding."""
import ctypes as c
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / 'actual_forecast_probe'))
from probe import API, Callback, TensorPrefix, P, F, I


def run(model_path, cases, output, capture=False):
    api = API()
    api.ggml_backend_load_all_from_path(os.fsencode(api.root))
    api.llama_backend_init()
    model = ctx = None
    current, nt = '', 0
    activations, errors = {}, []
    watch = {f'{kind}-{layer}'.encode() for kind in ('Qcur_normed', 'l_out') for layer in (13, 24, 34)}

    @Callback
    def callback(ptr, ask, _):
        try:
            name = api.ggml_get_name(ptr)
            wanted = bool(current) and name in watch
            if ask:
                return wanted
            if not wanted:
                return True
            tensor = c.cast(ptr, c.POINTER(TensorPrefix)).contents
            shape = tuple(tensor.ne)
            if tensor.type != 0 or not tensor.buffer or tensor.nb[0] != 4:
                raise ValueError('Expected allocated native F32 activation')
            if name.startswith(b'Qcur'):
                expected = (128, 32, nt, 1)
                rows, width = nt, 128 * 32
            else:
                expected, rows, width = (2560, nt, 1, 1), nt, 2560
            if shape != expected:
                raise ValueError(f'Unexpected activation {name!r}: {shape} != {expected}')
            stride = tensor.nb[2] if name.startswith(b'Qcur') else tensor.nb[1]
            if stride != width * 4:
                raise ValueError('Activation token stride is not contiguous')
            data = (F * width)()
            api.ggml_backend_tensor_get(ptr, data, stride * (rows - 1), width * 4)
            values = np.ctypeslib.as_array(data).copy()
            if not np.isfinite(values).all():
                raise ValueError('Nonfinite activation')
            key = current + '__' + name.decode()
            if key in activations:
                raise ValueError('Duplicate activation')
            activations[key] = values
            return True
        except Exception as exc:
            errors.append(str(exc))
            return False

    results = []
    warm = dict(prompt='<|im_start|>user\nReply only OK.<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n', expected='OK')
    started = time.perf_counter()
    try:
        mp = api.llama_model_default_params()
        mp.n_gpu_layers = 24
        model = api.llama_model_load_from_file(os.fsencode(model_path), mp)
        if not model or api.llama_model_n_layer(model) != 36 or api.llama_model_n_embd(model) != 2560:
            raise RuntimeError('Wrong model architecture or load failure')
        cp = api.llama_context_default_params()
        cp.n_ctx, cp.n_batch, cp.n_ubatch, cp.n_seq_max = 512, 480, 480, 1
        cp.n_threads = cp.n_threads_batch = 4
        if capture:
            cp.cb_eval = c.cast(callback, P).value
        ctx = api.llama_init_from_model(model, cp)
        if not ctx:
            raise RuntimeError('Context failed')
        loaded = time.perf_counter()
        vocab = api.llama_model_get_vocab(model)
        for case, row in [('warm', warm), *cases.items()]:
            api.llama_memory_clear(api.llama_get_memory(ctx), True)
            greedy = api.llama_sampler_init_greedy()
            try:
                start = time.perf_counter()
                raw = row['prompt'].encode()
                tokens = (I * 480)()
                nt = api.llama_tokenize(vocab, raw, len(raw), tokens, len(tokens), False, True)
                if not 0 < nt <= 480:
                    raise RuntimeError(f'Prompt too long: {case}: {nt}')
                current = case if capture else ''
                if api.llama_decode(ctx, api.llama_batch_get_one(tokens, nt)) != 0:
                    raise RuntimeError('Prefill failed')
                api.llama_synchronize(ctx)
                current = ''
                if errors:
                    raise RuntimeError(errors)
                parts, ids, ttft, eos = [], [], None, False
                for _ in range(16):
                    token = api.llama_sampler_sample(greedy, ctx, -1)
                    if api.llama_vocab_is_eog(vocab, token):
                        eos = True
                        break
                    buf = c.create_string_buffer(512)
                    length = api.llama_token_to_piece(vocab, token, buf, len(buf), 0, False)
                    if not 0 <= length <= len(buf):
                        raise RuntimeError('Token text exceeds buffer')
                    parts.append(buf.raw[:length]); ids.append(token)
                    if ttft is None and length:
                        ttft = (time.perf_counter() - start) * 1000
                    one = (I * 1)(token)
                    if api.llama_decode(ctx, api.llama_batch_get_one(one, 1)) != 0:
                        raise RuntimeError('Generation failed')
                api.llama_synchronize(ctx)
                end = time.perf_counter()
                answer = b''.join(parts).decode('utf8')
                if capture and any(case + '__' + name.decode() not in activations for name in watch):
                    raise RuntimeError(f'Missing expected activation for {case}')
                results.append(dict(case=case, raw=answer, expected=row['expected'],
                                    correct=eos and answer.strip() == row['expected'], eos=eos,
                                    prompt_tokens=nt, output_ids=ids, ttft_ms=ttft,
                                    total_ms=(end-start)*1000, start=start, end=end))
            finally:
                api.llama_sampler_free(greedy)
        with Path(output).open('x', encoding='utf8') as f:
            json.dump(dict(model=str(model_path), capture=capture, load_ms=(loaded-started)*1000,
                           results=results), f, indent=2)
        if activations:
            with Path(output).with_suffix('.npz').open('xb') as f:
                np.savez(f, **activations)
    finally:
        if ctx: api.llama_free(ctx)
        if model: api.llama_model_free(model)
        api.llama_backend_free()


if __name__ == '__main__':
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument('model', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--capture', action='store_true')
    args = p.parse_args()
    rows = json.loads((ROOT / 'cases-v2.json').read_text())
    if args.capture:
        # Mechanistic tests: one failing old actual/forecast pair and one matched new pair.
        keys = [k for k, v in rows.items() if v['split'] == 'discovery'][:2]
        keys += ['suffix_legend-0-actual', 'suffix_legend-0-forecast']
        rows = {k: rows[k] for k in keys}
    run(args.model, rows, args.output, args.capture)
