"""Independently parse exported output, validate frozen inputs and count pairs."""
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
import sys

HERE=Path(__file__).resolve().parent
def digest(b): return hashlib.sha256(b).hexdigest()
def main(path,expected):
    evidence=path.read_bytes();assert digest(evidence)==expected
    obj=json.loads(evidence); fs=obj['files']
    assert set(fs)==set(obj['sha256']) and all(digest(t.encode())==obj['sha256'][n] for n,t in fs.items())
    for n in ['study.py','protocol.md','design.py','cases.json']:
        assert fs[n]==(HERE/n).read_text(encoding='utf8')
    freeze=json.loads(fs['freeze.json'])
    assert all(obj['sha256'][n]==h for n,h in freeze.items())
    cs={v['id']:v for v in json.loads(fs['cases.json'])}
    rows=list(map(json.loads,fs['rows.jsonl'].splitlines()))
    arms=['stock','rule','select','two_step']
    assert len(cs)==72 and len(rows)==288==len({(r['id'],r['arm']) for r in rows})
    assert json.loads(fs['done.json'])['rows']==len(rows)
    tallies=defaultdict(Counter); times=defaultdict(list); by={}; gaps=defaultdict(list)
    def clean(s):
        s=s.strip()
        try: val=json.loads(s); return val if type(val) is str else 'INVALID'
        except ValueError:return 'INVALID'
    for r in rows:
        c=cs[r['id']];a=r['arm'];assert a in arms
        trace=r['traces']
        if a=='stock': assert r['answer']==trace[0]['raw'].strip()
        if a=='select':assert r['answer']==clean(trace[0]['raw'])
        if a=='two_step':
            gate=clean(trace[0]['raw'])
            assert r['answer']==(trace[1]['raw'].strip() if gate=='SUFFICIENT' else 'UNKNOWN' if gate in ('CONFLICT','MISSING') else 'INVALID')
        g=c['gold'];s=r['answer'].strip()
        m=re.fullmatch(r'([AB]):\s*([0-9]+)',s);known=g['value'] is not None
        valid=bool(m or s=='UNKNOWN'); correct=bool(m and int(m[2])==g['value'] and m[1] in g['any_support']) if known else s=='UNKNOWN'
        assert (r['supported'],r['answered'],r['valid'])==(correct,bool(m),valid)
        variant=c['view']; split=c['split'];by[r['id'],a]=(correct,r['answer']);times[a].append(r['seconds'])
        counted=dict(total=1,correct=int(correct),known=int(known),useful=int(known and correct),
            invalid=int(not valid),conflict=int(variant in ('conflict','reversed')),
            conflicting_answers=int(bool(m) and variant in ('conflict','reversed')),
            removed=int(variant=='removed'),missing_answers=int(bool(m) and variant=='removed'))
        for key in [(a,'all'),(a,split),(a,variant)]:tallies[key].update(counted)
        if not correct:gaps[a].append((r['id'],r['answer'],g))
    print('Done:',fs['done.json'],'GPU:',fs['runtime.json'])
    for a in arms:
        latency=sorted(times[a]);print(a,'p50/p95',round(statistics.median(latency),4),round(latency[math.ceil(.95*len(latency))-1],4))
        for k in ['all','workplace','cpython','agree','scope','example','conflict','reversed','removed']:print(k,dict(tallies[a,k]))
        changes=Counter((by[i,'stock'][0],by[i,a][0]) for i in cs);print('paired',changes)
        flips=sum(by[i,a][0]!=by[i.replace('/conflict','/reversed'),a][0] for i in cs if i.endswith('/conflict'))
        print('Order-sensitive correctness',flips,'/12; examples',gaps[a][:4])
    target=HERE/path.name
    if target.resolve()!=path.resolve():
        if not target.exists():
            with target.open('xb') as out:out.write(evidence)
        assert digest(target.read_bytes())==expected
if __name__=='__main__': main(Path(sys.argv[1]),sys.argv[2])
