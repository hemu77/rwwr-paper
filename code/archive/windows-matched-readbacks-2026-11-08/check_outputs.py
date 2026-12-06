"""Independent recount from literal responses and original subprocess results; no EDITH/LLM imports."""
import hashlib
import json
from collections import Counter
from pathlib import Path
import re
import sys
root=Path(sys.argv[1])
cases={c['id']:c for c in json.loads((root/'cases.json').read_text())}
launch={r['id']:r['exit_code'] for r in json.loads((root/'launches.json').read_text())}
rows=[json.loads(line) for line in (root/'rows.jsonl').read_text().splitlines()]
assert len(rows)==len({(r['id'],r['arm']) for r in rows})==90
stats=Counter(); bycase={}
for r in rows:
    c=cases[r['id']]
    if c['kind'] in ('old_failure_after_retry','named_success_after_regression'):
        expected=launch[c['question'].split()[2]]
    elif c['kind'] in ('recovered_latest','stale_success_latest_failed'):
        expected=launch[c['feed'][-1]['id']]
    else:
        expected=None
    assert expected==c['code']
    if r['arm']=='A':
        raw=json.loads(r['text']);val=raw['exit_code'];ans=raw['verdict']
    else:
        m=re.match(r'^(Yes|No)\. The host recorded exit code (-?\d+)\.',r['text'])
        if m: ans=m[1].upper();val=int(m[2])
        else:
            assert "can't verify" in r['text'] or 'no verified process exit' in r['text']
            ans='unknown';val=None
    assert (ans,val)==(r['verdict'],r['code'])
    want='unknown' if expected is None else 'YES' if expected==0 else 'NO'
    assert want==c['gold']
    bycase.setdefault(r['id'],{})[r['arm']]=(ans,val)
    if ans==want and val==expected:stats[r['arm']]+=1
common=[k for k,d in bycase.items() if all(ans in ('YES','NO') for ans,val in d.values())]
common_hits={a:sum(bycase[k][a]==(cases[k]['gold'],cases[k]['code']) for k in common) for a in 'ABC'}
print(dict(correct=dict(stats),common_definitive=len(common),common_hits=common_hits,
           raw_sha256=hashlib.sha256((root/'rows.jsonl').read_bytes()).hexdigest()))
