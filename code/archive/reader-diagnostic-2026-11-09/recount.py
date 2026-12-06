"""Read-only recount; does not import the case author, rule or model caller."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import sys
import statistics as st

root=Path(sys.argv[1])
cases=json.loads((root/'cases.json').read_text())
frozen=json.loads((root/'freeze.json').read_text())
assert hashlib.sha256((root/'cases.json').read_bytes()).hexdigest()==frozen['cases_sha']
assert hashlib.sha256((root/'examples.json').read_bytes()).hexdigest()==frozen['examples_sha']
lookup={c['id']:c for c in cases}
assert len(lookup)==48
for b in {c['bundle'] for c in cases}:
    four={c['variant']:c for c in cases if c['bundle']==b}
    a=four['original'];base=a['packet']
    assert base['sources'][1]['authority']=='current' and base['sources'][0]['authority']=='obsolete'
    for c in four.values():
        assert c['packet']['question']==base['question'] and c['packet']['target']==base['target']
    for variant,idx in [('current_changed',1),('stale_changed',0)]:
        changed=four[variant]['packet']
        assert changed['sources'][1-idx]==base['sources'][1-idx]
        before={c['id']:c['text'] for c in base['sources'][idx]['clauses']}
        after={c['id']:c['text'] for c in changed['sources'][idx]['clauses']}
        assert before.keys()==after.keys()
        assert sum(before[k]!=after[k] for k in before)==1
    expected=next(c for c in base['sources'][1]['clauses'] if c['id']==a['gold']['support'][-1])
    number=re.findall(r'\b(\d+) '+re.escape(base['target']['unit'])+r'\b',expected['text'])
    assert len(number)==1 and int(number[0])==a['gold']['value']
    for variant in ('original','current_changed','stale_changed'):
        c=four[variant]
        applicable=next(cl for cl in c['packet']['sources'][1]['clauses'] if cl['id']==expected['id'])
        n=re.findall(r'\b(\d+) '+re.escape(base['target']['unit'])+r'\b',applicable['text'])
        assert len(n)==1 and int(n[0])==c['gold']['value']
    missing=four['removed']
    assert missing['gold']==dict(decision='abstain',value=None,support=[])
    assert missing['packet']['sources'][0]==base['sources'][0]
    assert missing['packet']['sources'][1]['clauses']==[
        cl for cl in base['sources'][1]['clauses'] if cl['id']!=expected['id']]

rows=[json.loads(x) for x in (root/'rows.jsonl').read_text().splitlines()]
assert len(rows)==len({(r['id'],r['arm']) for r in rows})==144
scores={}
for r in rows:
    c=lookup[r['id']];gold=c['gold']
    try:d=json.loads(r['raw'])
    except (ValueError,TypeError):d={}
    valid=(isinstance(d,dict) and set(d)=={'decision','value','support'} and isinstance(d.get('support'),list)
           and all(isinstance(i,str) for i in d['support']) and
           (d.get('decision')=='answer' and type(d.get('value')) is int or
            d.get('decision')=='abstain' and d.get('value') is None))
    semantic=bool(valid and d['decision']==gold['decision'] and d['value']==gold['value'])
    current={cl['id'] for s in c['packet']['sources'] if s['authority']=='current' for cl in s['clauses']}
    support=bool(semantic and set(d['support'])<=current and
                 (gold['value'] is None or set(gold['support'])<=set(d['support'])))
    assert (valid,semantic,support)==tuple(r['scores'][s] for s in ('valid','semantic','supported'))
    # Separate content from a citation/schema failure. Keep the frozen strict scorer above unchanged.
    meaning_valid=(isinstance(d,dict) and
                   (d.get('decision')=='answer' and type(d.get('value')) is int or
                    d.get('decision')=='abstain' and d.get('value') is None))
    meaning=bool(meaning_valid and d['decision']==gold['decision'] and d['value']==gold['value'])
    scores[r['id'],r['arm']]=dict(semantic=semantic,supported=support,meaning_only=meaning)
out={}
for arm in ('stock','rule','fewshot'):
    rr=[r for r in rows if r['arm']==arm]
    hit=lambda id: scores[id,arm]['supported']
    original=[c for c in cases if c['variant']=='original']
    correct_original=[c for c in original if hit(c['id'])]
    out[arm]=dict(n=48,semantic=sum(scores[r['id'],arm]['semantic'] for r in rr),
        meaning_only=sum(scores[r['id'],arm]['meaning_only'] for r in rr),
        answered_when_missing=sum(lookup[r['id']]['gold']['decision']=='abstain'
            and json.loads(r['raw']).get('decision')=='answer' for r in rr if r['raw']),
        meaning_by_variant={v:sum(scores[r['id'],arm]['meaning_only'] for r in rr
                                 if lookup[r['id']]['variant']==v)
                            for v in ('original','current_changed','stale_changed','removed')},
        supported=sum(hit(r['id']) for r in rr),
        originally_correct=len(correct_original),
        conditional_pairs={v:dict(passed=sum(hit(c['bundle']+'/'+v) for c in correct_original),
                                  denominator=len(correct_original))
                           for v in ('current_changed','stale_changed','removed')},
        full_bundles=sum(all(hit(c['id']) for c in cases if c['bundle']==b) for b in {c['bundle'] for c in cases}),
        warm_median_s=st.median(r['seconds'] for r in rr),
        warm_p95_s=sorted(r['seconds'] for r in rr)[45])
print(json.dumps(out,indent=2))
