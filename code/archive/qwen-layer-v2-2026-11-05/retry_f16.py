"""Retry only a zero-response port-preflight failure; preserve the failed attempt."""
from datetime import datetime,timezone
import json
from pathlib import Path
import socket
import subprocess
import sys
import time
from finish_research_recovery import cleanup_group

root=Path(sys.argv[1]).resolve();out=root/'gguf-eval-f16';saved=root/'gguf-eval-f16-port-preflight-failed'
status=json.loads((out/'completion.json').read_text())
if out.is_symlink() or saved.exists() or out.parent!=root or status['state']!='failed' or status['completed']!=0 or 'Address already in use' not in status['error']:
    raise ValueError('Not the observed empty port-preflight failure')
for port in (18761,18762):
    with socket.socket() as s:s.bind(('127.0.0.1',port))
out.rename(saved)
deadline=datetime.fromisoformat('2026-11-05T10:51:00+00:00').timestamp()
remaining=min(600,deadline-time.time())
if remaining<30:raise TimeoutError('Safety deadline reached')
def event(state):
    with (root/'aligned-pipeline.log').open('a') as f:f.write('aligned-f16 '+state+' '+datetime.now(timezone.utc).isoformat()+'\n')
event('START')
with (root/'f16-retry.log').open('x') as log:
    p=subprocess.Popen([sys.executable,str(root/'sources/evaluate_gguf_aligned.py'),'--root',str(root),'--exports','exports-aligned','--precision','f16'],stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    try:
        if p.wait(timeout=remaining)!=0:raise RuntimeError('F16 retry failed')
    finally:cleanup_group(p)
event('COMPLETE')
print('F16_RETRY_COMPLETE',flush=True)
