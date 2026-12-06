"""Secondary post-hoc wrapper-insensitive check. Raw strict results remain intact."""
import json
from pathlib import Path
import re
import statistics
import sys

root=Path(sys.argv[1])
cases={c['id']:c for c in json.loads((root/'cases.json').read_text())}
out={};rows=[json.loads(s) for s in (root/'rows.jsonl').read_text().splitlines()]
for arm in ('improved_rule','default_rule','fewshot'):
    result=[];errors=[]
    for r in rows:
        if r['arm']!=arm:continue
        raw=r['raw'].strip()
        m=re.fullmatch(r'```(?:json)?\s*\n(.*?)\n```',raw,re.S)
        if m:raw=m[1]
        try:d=json.loads(raw)
        except (ValueError,TypeError):d={}
        c=cases[r['id']];g=c['gold']
        valid=(isinstance(d,dict) and
               (d.get('decision')=='answer' and type(d.get('value')) is int or
                d.get('decision')=='abstain' and d.get('value') is None))
        meaning=bool(valid and d['decision']==g['decision'] and d['value']==g['value'])
        current={cl['id'] for src in c['packet']['sources'] if src['authority']=='current' for cl in src['clauses']}
        supported=bool(meaning and isinstance(d.get('support'),list)
                       and all(isinstance(s,str) for s in d['support']) and
                       set(g['support'])<=set(d['support'])<=current)
        result.append(dict(id=r['id'],family=c['family'],variant=c['variant'],meaning=meaning,
                           supported=supported,recovered_wrapper=m is not None))
        if not meaning:errors.append(dict(id=r['id'],expected=g,decoded=d))
    out[arm]=dict(meaning=sum(r['meaning'] for r in result),supported=sum(r['supported'] for r in result),
        wrappers=sum(r['recovered_wrapper'] for r in result),
        variants={v:sum(r['meaning'] for r in result if r['variant']==v)
                  for v in ('original','current_changed','stale_changed','removed')},
        errors=errors)
print(json.dumps(out,indent=2))
