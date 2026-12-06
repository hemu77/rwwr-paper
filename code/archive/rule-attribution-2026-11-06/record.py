"""Seal an immutable, human-readable comparison only after the candidate passes."""
import hashlib
import json
from pathlib import Path
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

d=Path(sys.argv[1]).resolve()
tag=sys.argv[2]
assert d.name=='rules-attribution-01' and tag in ('trial6','trial7','trial8','trial9')
def doc(n): return json.loads((d/n).read_bytes())
def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def put(n,data):
    raw=json.dumps(data,ensure_ascii=False,indent=2).encode()
    with (d/n).open('xb') as f: f.write(raw)
    assert (d/n).read_bytes()==raw
tests=doc(tag+'-tests.json')
assert tests['code']==0 and not doc('shutdown.json')['idle'] and not doc('shutdown.json')['truncation']
dest=Path(tempfile.mkdtemp())
with zipfile.ZipFile(d.parent/'rfc6455-summarizer-01/after.zip') as z: z.extractall(dest)
with zipfile.ZipFile(d/(tag+'.zip')) as z: z.extractall(dest)
env={**os.environ,'PYTHONPATH':str(dest)}
gateway=subprocess.run([sys.executable,str(d/'gateway-check.py')],env=env,cwd=dest,capture_output=True,text=True)
assert gateway.returncode==0,(gateway.stdout,gateway.stderr)
cases=doc('cases.json')['cases']
final=doc(tag+'-replay.json')
assert [r['id'] for r in final]==[c['id'] for c in cases]
rows=[]
for case, replay in zip(cases,final):
    b=doc('base-'+case['id']+'.json')
    assert b['source_sha']==case['sha'] and not b['error'] and b['rows']
    assert all(not v['injected'] and v['finish']=='stop' for v in b['rows'])
    assert all(row['status'] in ('abstain','source-exact') for row in replay['checks'])
    rows.append(dict(id=case['id'],source_sha=case['sha'],chars=len(case['text']),baseline_s=b['seconds'],
                     baseline_calls=len(b['rows']),baseline=''.join(v for k,v in b['events'] if k=='delta'),
                     verified_path_s=replay['seconds'],candidate=replay['checks']))
audit=dict(model=doc('model.json'),candidate=tag,tests=tests['log'],gateway=gateway.stdout.strip(),
           files={s:digest(dest/s) for s in ('edith/document_analysis.py','edith/rule_evidence.py','tests/edith/test_normative_rule_evidence.py')},
           no_gpu_process=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()=='',
           runs=rows)
assert audit['no_gpu_process']
put('RESULTS.json',audit)
files={p.name:digest(p) for p in d.iterdir() if p.is_file() and p.suffix in ('.json','.py','.zip')}
assert all(f in files for f in (tag+'.zip','RESULTS.json','cases.json','red.json','shutdown.json','baseline.py','candidate.py','gateway-check.py','record.py'))
put('SHA256.json',files)
assert all(digest(d/k)==v for k,v in doc('SHA256.json').items())
print('ARCHIVE VERIFIED',len(files),audit['tests'].strip(),audit['gateway'],flush=True)
for row in rows: print(row['id'],row['chars'],row['baseline_s'],row['verified_path_s'],[r['status'] for r in row['candidate']])
