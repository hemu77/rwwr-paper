"""Recount the separate synthetic GPU pilot, not the main experiment."""
from collections import Counter
from pathlib import Path
import json
ROOT=Path(__file__).resolve().parent
def check(cases,rows):
    ids={x['id']:x for x in cases}
    if len(ids)!=len(cases):raise ValueError('duplicate case')
    arms=('stock','check_relation','overlap')
    all_pairs={(i,a) for i in ids for a in arms}
    got={(r['id'],r['arm']) for r in rows}
    if all_pairs!=got or len(got)!=len(rows):raise ValueError('incomplete, duplicate or unknown dispatch')
    labels={'original','swap','stale_edit','removed','conflict'}
    fam={c['family'] for c in cases}
    if any({(c['view'],c['order']) for c in cases if c['family']==f}!={(v,o) for v in labels for o in (0,1)} for f in fam):raise ValueError('incomplete family')
    results={}
    for arm in arms:
        a={r['id']:r['answer'] for r in rows if r['arm']==arm}
        def hit(c):return c['gold']==a[c['id']]
        results[arm]={'supported':sum(hit(c) for c in cases if c['view'] in ('original','swap','stale_edit')),
                      'removed':sum(hit(c) for c in cases if c['view']=='removed'),'conflict':sum(hit(c) for c in cases if c['view']=='conflict'),
                      'all_family':sum(all(hit(c) for c in cases if c['family']==f) for f in fam)}
    return results
if __name__=='__main__':
    print(json.dumps(check(json.loads((ROOT/'cases.json').read_bytes()),[json.loads(l) for l in (ROOT/'rows.jsonl').read_bytes().splitlines()]),indent=2))
