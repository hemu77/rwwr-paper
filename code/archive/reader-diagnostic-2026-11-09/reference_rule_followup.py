"""Post-hoc alias extension, not an untouched holdout or another model arm."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('reader_study',HERE/'study.py')
base=importlib.util.module_from_spec(spec);spec.loader.exec_module(base)
def extended(p):
    normalized=deepcopy(p)
    for source in normalized['sources']:
        for c in source['clauses']:
            c['text']=re.sub(r'governed by waiver ([A-Za-z]+)',r'follows rule \1',c['text'])
            c['text']=re.sub(r'^Waiver ([A-Za-z]+) leaves',r'Rule \1: leaves',c['text'])
    return base.rule(normalized)
if __name__=='__main__':
    root=Path(sys.argv[1])
    cases=json.loads((root/'cases.json').read_text())
    results=[]
    for c in cases:
        result=extended(c['packet'])
        results.append(dict(id=c['id'],prediction=result,score=base.score(json.dumps(result),c['packet'],c['gold'])))
    # New small rule-only controls, not evidence of model transfer or an independent case author.
    p=base.packet('garden coordinator','frost inspection','crates',[
        base.clause('ref','For the garden coordinator, frost inspection is governed by waiver Quartz.'),
        base.clause('live','Waiver Quartz leaves the normal rule inactive and sets a maximum of 18 crates.')],[
        base.clause('old','During frost inspection the garden coordinator may carry 42 crates.')])
    assert extended(p)==dict(decision='answer',value=18,support=['ref','live'])
    p['sources'][1]['clauses'][1]['text']=p['sources'][1]['clauses'][1]['text'].replace('18 crates','25 crates')
    assert extended(p)['value']==25
    p['sources'][0]['clauses'][0]['text']=p['sources'][0]['clauses'][0]['text'].replace('42 crates','39 crates')
    assert extended(p)['value']==25
    p['sources'][1]['clauses'].pop()
    assert extended(p)['decision']=='abstain'
    base.save(root/'posthoc-rule.json',dict(kind='post-hoc, same cases',rows=results,additional_controls=4,
                                          code_sha256=base.sha(Path(__file__))))
    print('post-hoc rule supported',sum(r['score']['supported'] for r in results),'/48; four new rule-only controls passed')
