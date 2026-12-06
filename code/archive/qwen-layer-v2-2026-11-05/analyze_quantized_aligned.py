"""Measure whether quantization preserves each learned delta; no weight editing."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import numpy as np


def delta_metrics(reference,quantized):
    x=np.asarray(reference,dtype=np.float64).ravel();y=np.asarray(quantized,dtype=np.float64).ravel()
    if x.shape!=y.shape or not(np.isfinite(x).all() and np.isfinite(y).all()):raise ValueError('Invalid delta arrays')
    nx=float(np.linalg.norm(x));ny=float(np.linalg.norm(y))
    return {'reference_norm':nx,'quantized_norm':ny,'norm_ratio':ny/nx if nx else None,
        'cosine_alignment':float(np.dot(x,y)/(nx*ny)) if nx and ny else None,
        'relative_error':float(np.linalg.norm(y-x)/nx) if nx else None}


def main(root,exports='exports-v2'):
    root=Path(root).resolve();out=root/exports;sys.path.insert(0,str(root/'llama.cpp/gguf-py'))
    import gguf
    if not Path(gguf.__file__).resolve().is_relative_to(root/'llama.cpp/gguf-py'):raise ValueError('Wrong reader')
    names=['stock-f16','candidate-f16','stock-Q4_K_M','candidate-Q4_K_M']
    readers={n:gguf.GGUFReader(str(out/(n+'.gguf'))) for n in names}
    tensors={n:{t.name:t for t in r.tensors} for n,r in readers.items()}
    if not all(set(t)==set(tensors[names[0]]) for t in tensors.values()):raise ValueError('Tensor inventory mismatch')
    rows=[];unchanged=0
    for name in sorted(tensors[names[0]]):
        ts=[tensors[n][name] for n in names]
        edited=bool(re.fullmatch(r'blk\.\d+\.attn_[qv]\.weight',name))
        same16=hashlib.sha256(ts[0].data).digest()==hashlib.sha256(ts[1].data).digest()
        same4=hashlib.sha256(ts[2].data).digest()==hashlib.sha256(ts[3].data).digest()
        if not edited:
            if not same16 or not same4:raise ValueError('Unexpected edit outside approved q/v projections: '+name)
            unchanged+=1;continue
        decoded=[gguf.dequantize(t.data,t.tensor_type).astype(np.float32) for t in ts]
        delta16=decoded[1]-decoded[0];delta4=decoded[3]-decoded[2]
        stats=delta_metrics(delta16,delta4)
        rows.append({'tensor':name,'block_zero_based':int(name.split('.')[1]),'unchanged_after_quantization':same4,**stats})
    if len(rows)!=72:raise ValueError('Expected 72 learned projection deltas')
    report={'scope':'F16 merged delta versus matched Q4 delta; descriptive, not behavioral accuracy.',
        'unchanged_other_tensors':unchanged,'changed_projections':len(rows),'layers':rows,
        'warning':'A norm ratio above one is amplified distortion, not more learning or percent retained.'}
    with (out/'quantization-delta-analysis.json').open('x') as f:json.dump(report,f,indent=2)
    print('DELTA_ANALYSIS',json.dumps({'unchanged_other_tensors':unchanged,'projections':len(rows),
        'median_alignment':float(np.median([r['cosine_alignment'] for r in rows if r['cosine_alignment'] is not None])),
        'median_relative_error':float(np.median([r['relative_error'] for r in rows]))}),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--exports',choices=['exports-v2','exports-aligned'],default='exports-v2');a=p.parse_args();main(a.root,a.exports)
