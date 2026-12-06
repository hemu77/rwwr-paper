"""Independent of the runner: grade saved outputs against pre-frozen labels, never call a model."""
from collections import Counter
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import statistics as st
import sys

def summarize(folder):
    load=lambda name:json.loads((folder/name).read_text())
    digest=lambda name:sha256((folder/name).read_bytes()).hexdigest()
    assert digest('cases.json')==load('freeze.json')['cases']
    assert digest('launches.json')==load('freeze.json')['launches']
    cases={c['id']:c for c in load('cases.json')}
    rows=[json.loads(s) for s in (folder/'rows.jsonl').read_text().splitlines()]
    assert Counter((r['id'],r['arm']) for r in rows)==Counter(product(cases,'ABC'))
    out={}
    hit=lambda r,c:r['verdict']==c['gold'] and (r['code'] is None if c['code'] is None
                 else type(r['code']) is int and r['code']==c['code'])
    families={c['family'] for c in cases.values()}
    by_arm={}
    for arm in 'ABC':
        armrows={r['id']:r for r in rows if r['arm']==arm};by_arm[arm]=armrows
        times=[r['seconds'] for r in armrows.values()]
        vals=Counter()
        for k,r in armrows.items():
            c=cases[k];ok=hit(r,c)
            vals['correct']+=ok
            vals['known_correct']+=ok and c['gold']!='unknown'
            vals['abstentions_correct']+=ok and c['gold']=='unknown'
            vals['yes_without_support']+=(r['verdict']=='YES' and c['gold']!='YES')
            vals['unsupported_definitive']+=(r['verdict'] in ('YES','NO') and c['gold']=='unknown')
            vals['wrong_on_known']+=(not ok and c['gold']!='unknown' and r['verdict']!='unknown')
            vals['unnecessary_abstention']+=(r['verdict']=='unknown' and c['gold']!='unknown')
            vals['invalid']+=r['verdict'] not in ('YES','NO','unknown')
            assert r['sqlite_unchanged']
        by_fam={f:sum(hit(r,cases[k]) for k,r in armrows.items() if cases[k]['family']==f) for f in families}
        out[arm]={**vals,'family_hits':by_fam,'median_s':st.median(times),'p95_s':sorted(times)[28],
                  'known_median_s':st.median(r['seconds'] for k,r in armrows.items() if cases[k]['gold']!='unknown'),
                  'origin':dict(Counter(r['wording'] for r in armrows.values())),
                  'errors':[k for k,r in armrows.items() if not hit(r,cases[k])]}
    out['counts']=dict(Counter(c['gold'] for c in cases.values()))
    out['rows_sha256']=digest('rows.jsonl')
    out['B_C_identical_text']=sum(by_arm['B'][k]['text']==by_arm['C'][k]['text'] for k in cases)
    for a,b in [('A','B'),('B','C')]:
        delta=[(out[b]['family_hits'][f]-out[a]['family_hits'][f])/10 for f in sorted(families)]
        boots=sorted(st.mean(group) for group in product(delta,repeat=len(delta)))
        out[f'{b}_minus_{a}']=dict(mean=st.mean(delta),cluster_bootstrap_95=[boots[0],boots[-1]],
                                   clusters=len(families))
    return out
if __name__=='__main__': print(json.dumps(summarize(Path(sys.argv[1])),indent=2))
