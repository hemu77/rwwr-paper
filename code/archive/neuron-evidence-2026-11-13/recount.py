"""Recount downloaded rows without importing the trial runner or loading Qwen."""
import collections
import json
from pathlib import Path
import statistics
import sys


def recount(folder):
    freeze=json.loads((folder/'freeze.json').read_text(encoding='utf8'))
    cases={x['id']:x for x in freeze['cases']}
    rows=[json.loads(l) for l in (folder/'rows.jsonl').read_text(encoding='utf8').splitlines()]
    assert len(cases)==92 and len(rows)==124 and len({(r['id'],r['arm']) for r in rows})==124
    agg=collections.defaultdict(collections.Counter)
    rawby={}; failures=[]; unique_times=[]
    for r in rows:
        c=cases[r['id']]; key=(c.get('split','archive'),r['arm'])
        assert r['arm']=='filtered' or key==('archive','raw')
        s=r['raw'].strip().splitlines()
        if len(s)>2 and s[0] in ('\x60\x60\x60','\x60\x60\x60json') and s[-1]=='\x60\x60\x60':s=s[1:-1]
        try:d=json.loads('\n'.join(s))
        except ValueError:d=None
        g=c['gold']
        valid=isinstance(d,dict) and ((type(d.get('value')) is int and d.get('decision')=='answer') or
                                      (d.get('value') is None and d.get('decision')=='abstain'))
        ok=bool(valid and d['decision']==g['decision'] and d['value']==g['value'])
        cites=d.get('support') if valid else None
        allowed={v['id'] for t in c['packet']['sources'] if t['authority']=='current' for v in t['clauses']}
        supported=bool(ok and isinstance(cites,list) and all(type(v) is str for v in cites)
                       and set(g['support'])<=set(cites)<=allowed)
        assert (r['valid'],r['meaning'],r['supported'])==(bool(valid),ok,supported)
        bad=bool(valid and d['decision']=='answer' and g['value'] is None)
        assert r['unsupported_answer']==bad
        tally=agg[key];tally.update(dict(n=1,meaning=int(ok),supported=int(supported),
             known=int(g['value'] is not None),missing=int(g['value'] is None),unsupported_answer=int(bad)))
        if not ok: failures.append(dict(id=r['id'],arm=r['arm'],actual=d,expected=g))
        if r['reused']: assert rawby[r['hash']]==r['raw']
        else: assert r['hash'] not in rawby;rawby[r['hash']]=r['raw'];unique_times.append(r['seconds'])
    out=dict(groups={'/'.join(k):v for k,v in agg.items()},unique_queries=len(unique_times),
             p50_s=statistics.median(unique_times),failures=failures)
    if (folder/'patches.jsonl').exists():
        patches=[json.loads(l) for l in (folder/'patches.jsonl').read_text().splitlines()]
        assert len(patches)==len({(r['target'],r['arm']) for r in patches})==36
        for r in patches:
            text=r['raw'].strip()
            if text.startswith('```') and text.endswith('```'):
                text='\n'.join(text.splitlines()[1:-1])
            answer=json.loads(text)
            for key,flag in [('target','target_correct'),('donor','donor_follow')]:
                gold=cases[r[key]]['gold']
                assert r[flag]==(answer['decision']==gold['decision'] and
                                 type(answer['value']) is type(gold['value']) and answer['value']==gold['value'])
        out['patches']={arm:{k:sum(r[k] for r in patches if r['arm']==arm)
                                for k in ('donor_follow','target_correct')} for arm in ('ranked','random','sham')}
    return out


if __name__=='__main__': print(json.dumps(recount(Path(sys.argv[1])),indent=2))
