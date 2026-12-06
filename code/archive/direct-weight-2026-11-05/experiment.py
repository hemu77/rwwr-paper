"""Sequential direct-weight research arms. Never load or modify production as a write target."""
import importlib.util
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from weights import digest, edit_research_copy, read_directory, read_f32

ROOT = Path(__file__).resolve().parent
SOURCE = Path(r'./research-models/llm\Qwen3-4B-Q4_K_M.gguf')
SCRATCH = ROOT / 'scratch-model.gguf'
STOCK_SHA = 'ab27b9bfa375a178d6cba48f3ad892b94b7739659dcc7aae8058ce0ffed6b328'
CASE_SHA = 'ae6d50a85871b96cac585926e1a684e9f67f47d1e54c3d54a355dc12be938680'


def save(path, obj):
    with path.open('x', encoding='utf8') as f:
        json.dump(obj, f, indent=2)


def main():
    if digest(SOURCE) != STOCK_SHA or digest(ROOT / 'cases-v2.json') != CASE_SHA:
        raise RuntimeError('Frozen source or case manifest differs')
    if SCRATCH.exists():
        raise RuntimeError('Scratch already exists; inspect the earlier run, do not overwrite it')
    with SOURCE.open('rb') as src, SCRATCH.open('xb') as dst:
        shutil.copyfileobj(src, dst, 8 * 1024 * 1024)
    if digest(SCRATCH) != STOCK_SHA:
        raise RuntimeError('Scratch copy verification failed')
    directory = read_directory(SOURCE)
    n24, n13 = 'blk.24.attn_q_norm.weight', 'blk.13.attn_q_norm.weight'
    q24, q13 = read_f32(SOURCE, directory, n24), read_f32(SOURCE, directory, n13)
    delta = q24.astype(float) * .1
    random_delta = np.random.default_rng(51105).standard_normal(q24.shape)
    random_delta *= np.linalg.norm(delta) / np.linalg.norm(random_delta)
    arms = [('stock', None, None), ('sham', None, None),
            ('target', n24, q24.astype(float) + delta),
            ('opposite', n24, q24.astype(float) - delta),
            ('random', n24, q24.astype(float) + random_delta),
            ('position', n13, q13.astype(float) * 1.1), ('restored', None, None)]
    spec = importlib.util.spec_from_file_location('pilot_monitor', ROOT.parent / 'EDITH_REPORT_PILOT_2026-11-03.py')
    monitor = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(monitor)
    sampler = monitor.Sampler()
    sampler.thread.start()
    summary = []
    try:
        for arm, name, values in arms:
            print(f'BEGIN {arm}', flush=True)
            change = None
            try:
                if name:
                    change = edit_research_copy(SOURCE, SCRATCH, name, values, STOCK_SHA)
                    save(ROOT / f'{arm}-weights.json', change)
                model = SOURCE if arm == 'stock' else SCRATCH
                sha = change['sha_after'] if change else STOCK_SHA
                for capture in (False, True):
                    output = ROOT / (arm + ('-capture' if capture else '-eval') + '.json')
                    cmd = [sys.executable, str(ROOT / 'runner.py'), str(model), str(output)]
                    if capture:
                        cmd.append('--capture')
                    start = time.perf_counter()
                    idle = sampler.read()
                    with output.with_suffix('.log').open('x', encoding='utf8') as log:
                        subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT,
                                       check=True, timeout=300, creationflags=subprocess.CREATE_NO_WINDOW)
                    end = time.perf_counter()
                    stats = dict(arm=arm, capture=capture, sha256=sha,
                                 wall_seconds=end-start, idle_mib=idle, **sampler.stats(start, end))
                    summary.append(stats)
                    save(output.with_suffix('.measurement.json'), stats)
                    result = json.loads(output.read_text())
                    rows = [r for r in result['results'] if r['case'] != 'warm']
                    print(json.dumps(dict(arm=arm, capture=capture,
                                          correct=sum(r['correct'] for r in rows), n=len(rows),
                                          seconds=round(end-start, 2), peak_mib=stats['peak_mib'])), flush=True)
            finally:
                # All subprocesses have exited (including timeout kill/wait) before any restoration.
                if change:
                    original = read_f32(SOURCE, directory, name)
                    rescue = edit_research_copy(SOURCE, SCRATCH, name, original, change['sha_after'])
                    save(ROOT / f'{arm}-restoration.json', rescue)
                    if rescue['sha_after'] != STOCK_SHA:
                        raise RuntimeError('Restoration hash does not match stock')
                if digest(SOURCE) != STOCK_SHA:
                    raise RuntimeError('Production source changed unexpectedly')
        save(ROOT / 'run-summary.json', summary)
        save(ROOT / 'preservation.json', {'source_sha256': digest(SOURCE),
                                         'scratch_sha256': digest(SCRATCH), 'stock_sha256': STOCK_SHA})
    finally:
        sampler.close()


if __name__ == '__main__':
    main()
