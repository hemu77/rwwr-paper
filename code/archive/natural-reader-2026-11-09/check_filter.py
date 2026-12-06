"""Independent integrity and literal-answer check for the six selected source-filter replays."""
import json
from pathlib import Path
import sys
import statistics
root=Path(sys.argv[1])
cases={c['id']:c for c in json.loads((root/'cases.json').read_text())}
folder=root/'source-filter-six';protocol=json.loads((folder/'protocol.json').read_text())
rows=[json.loads(s) for s in (folder/'rows.jsonl').read_text().splitlines()]
assert len(rows)==len({r['id'] for r in rows})==6 and {r['id'] for r in rows}==set(protocol['cases'])
passed=0
for r in rows:
    c=cases[r['id']]
    assert r['packet']=={**c['packet'],'sources':[s for s in c['packet']['sources'] if s['authority']=='current']}
    d=json.loads(r['raw']);gold=c['gold']
    ids={cl['id'] for s in r['packet']['sources'] for cl in s['clauses']}
    assert isinstance(d['support'],list) and all(isinstance(s,str) for s in d['support'])
    correct=(d['decision']==gold['decision'] and d['value']==gold['value']
             and (type(d['value']) is int if gold['decision']=='answer' else d['value'] is None)
             and set(gold['support'])<=set(d['support'])<=ids)
    assert bool(correct)==r['scores']['supported']
    passed+=correct
print(dict(n=len(rows),correct=passed,median_s=statistics.median(r['seconds'] for r in rows),
           only_change='source eligibility filter; no gold or changed current text'))
