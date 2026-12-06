"""Describe paired gains/losses, real discovery errors and exact causal outcomes from verified rows."""
from collections import Counter
import json
from pathlib import Path
from statistics import median

p=Path(__file__).resolve().parent/'downloaded-evidence'
def rows(file):return [json.loads(s) for s in (p/file).read_text(encoding='utf-8').splitlines()]
cs={r['id']:r for r in json.loads((p/'freeze.json').read_text(encoding='utf-8'))['cases']}
rs={(r['id'],r['arm']):r for r in rows('rows.jsonl')}
errors=[]; changes=Counter(); by=Counter()
for id,c in cs.items():
    r=rs[id,'filtered']
    if (id,'raw') in rs:
        a=rs[id,'raw']; changes[r['supported']-a['supported']]+=1
    if not r['meaning']:
        errors.append((id,c['gold']['decision'],c['gold']['value'],r['valid'],r['raw'].strip()[:250]))
    if c['gold']['value'] is None: by[c.get('split','archive'),c['variant'],'unsupported' if r['unsupported_answer'] else 'other']+=1
print('Archive support losses/ties/gains:',dict(changes))
print('Filtered semantic failures:',json.dumps(errors,ensure_ascii=True))
print('Filtered unknowns by source/variant:',dict(by))
print('Warm median raw/filtered, uncached only:',{
    a:median(r['seconds'] for r in rs.values() if r['arm']==a and not r['reused']) for a in ('raw','filtered')})
if (p/'patches.jsonl').exists():
    patch=rows('patches.jsonl')
    for a in ('sham','random','ranked'):
        sub=[r for r in patch if r['arm']==a]
        print(a,'donor/target',sum(x['donor_follow'] for x in sub),sum(x['target_correct'] for x in sub),
              'donor-follow families',dict(Counter(cs[r['target']]['family'] for r in sub if r['donor_follow'])),
              'changed from stock',sum(r['target_correct']!=rs[r['target'],'filtered']['meaning'] for r in sub))
