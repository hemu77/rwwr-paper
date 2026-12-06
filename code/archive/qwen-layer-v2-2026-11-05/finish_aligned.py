"""Bounded export correction and evaluations; no training or production writes."""
from datetime import datetime,timezone
import json
from pathlib import Path
import subprocess
import sys
import time
from finish_research_recovery import cleanup_group

root=Path(sys.argv[1]).resolve();sources=root/'sources'
deadline=datetime.fromisoformat('2026-11-05T10:51:00+00:00').timestamp()
stages=[('aligned-export','align_export.py',[],600),
        ('aligned-delta','analyze_quantized_aligned.py',['--exports','exports-aligned'],300),
        ('aligned-q4','evaluate_gguf_aligned.py',['--exports','exports-aligned','--precision','Q4_K_M'],1000),
        ('aligned-f16','evaluate_gguf_aligned.py',['--exports','exports-aligned','--precision','f16'],600)]
for name,script,args,cap in stages:
    remaining=min(cap,deadline-time.time())
    if remaining<30:raise TimeoutError('Allocation safety deadline reached')
    with (root/(name+'.log')).open('x') as log:
        print(name,'START',datetime.now(timezone.utc).isoformat(),flush=True)
        p=subprocess.Popen([sys.executable,str(sources/script),'--root',str(root),*args],stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
        try:
            if p.wait(timeout=remaining)!=0:raise RuntimeError(name+' failed; inspect preserved log')
        finally:cleanup_group(p)
    print(name,'COMPLETE',datetime.now(timezone.utc).isoformat(),flush=True)
print('ALIGNED_PIPELINE_COMPLETE',json.dumps({'production_ready':False}),flush=True)
