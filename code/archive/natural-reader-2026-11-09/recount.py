"""Independent literal-output scoring; no inference or imports from either rule."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import statistics
import sys

root=Path(sys.argv[1]);here=root.parent
frozen=json.loads((root/'freeze.json').read_text())
assert hashlib.sha256((root/'cases.json').read_bytes()).hexdigest()==frozen['hashes']['cases.json']
cases={c['id']:c for c in json.loads((root/'cases.json').read_text())}
sources={s['id']:s for s in json.loads((here/'sources.json').read_text(encoding='utf8'))}
assert len(cases)==32
for c in cases.values():
    src=sources[c['bundle']]
    assert c['packet']['question']==src['question'] and c['packet']['target']==src['target']
    assert c['packet']['sources'][0]['authority']=='obsolete' and c['packet']['sources'][1]['authority']=='current'
    current={cl['id']:cl['text'] for cl in c['packet']['sources'][1]['clauses']}
    if c['variant']=='removed':
        assert src['id']+'_definition' not in current and c['gold']['value'] is None
    else:
        wanted=src['changed'] if c['variant']=='current_changed' else src['value']
        text=src['body']
        if c['variant']=='current_changed':
            for old,new in src['replacements']:text=text.replace(old,new.format(n=wanted))
        assert current[src['id']+'_definition']==src['heading']+'\n'+text
        assert c['gold']==dict(decision='answer',value=wanted,support=[src['id']+'_definition'])
rows=[json.loads(line) for line in (root/'rows.jsonl').read_text().splitlines()]
assert Counter((r['id'],r['arm']) for r in rows)==Counter(
    (id,a) for id in cases for a in ('improved_rule','default_rule','fewshot'))
summary={}
for arm in ('improved_rule','default_rule','fewshot'):
    rr=[r for r in rows if r['arm']==arm];data={};errors=[]
    for r in rr:
        c=cases[r['id']];g=c['gold']
        try:d=json.loads(r['raw'])
        except (ValueError,TypeError):d={}
        v=bool(isinstance(d,dict) and (d.get('decision')=='answer' and type(d.get('value')) is int
                                    or d.get('decision')=='abstain' and d.get('value') is None))
        fmt=bool(v and set(d)=={'decision','value','support'} and isinstance(d['support'],list)
                 and all(isinstance(x,str) for x in d['support']))
        meaning=bool(v and d['decision']==g['decision'] and d['value']==g['value'])
        live={cl['id'] for src in c['packet']['sources'] if src['authority']=='current' for cl in src['clauses']}
        supported=bool(fmt and meaning and set(g['support'])<=set(d['support'])<=live)
        absent=bool(v and g['value'] is None and d['decision']=='answer')
        refusal=bool(v and g['value'] is not None and d['decision']=='abstain')
        scores=dict(valid=fmt,meaning=meaning,supported=supported,answered_missing=absent,
                    unnecessary_abstention=refusal)
        assert scores==r['scores']
        data[r['id']]=scores
        if not supported:errors.append(dict(id=r['id'],gold=g,prediction=d,meaning=meaning))
    for r in rr:r['gold']=cases[r['id']]['gold']
    summary[arm]=dict(meaning=sum(v['meaning'] for v in data.values()),supported=sum(v['supported'] for v in data.values()),
        known_correct=sum(data[r['id']]['meaning'] for r in rr if r['gold']['value'] is not None),
        missing_correct=sum(data[r['id']]['meaning'] for r in rr if r['gold']['value'] is None),
        answered_missing=sum(v['answered_missing'] for v in data.values()),
        unnecessary_abstention=sum(v['unnecessary_abstention'] for v in data.values()),
        invalid=sum(not v['valid'] for v in data.values()),
        complete_bundles=sum(all(data[c['id']]['supported'] for c in cases.values() if c['bundle']==b) for b in sources),
        by_variant={v:sum(data[c['id']]['meaning'] for c in cases.values() if c['variant']==v)
                    for v in ('original','current_changed','stale_changed','removed')},
        by_family={fam:sum(data[c['id']]['meaning'] for c in cases.values() if c['family']==fam)
                   for fam in ('openssh','sqlite','github')},
        median_s=statistics.median(r['seconds'] for r in rr),p95_s=sorted(r['seconds'] for r in rr)[30],errors=errors)
summary['rows_sha256']=hashlib.sha256((root/'rows.jsonl').read_bytes()).hexdigest()
print(json.dumps(summary,indent=2))
