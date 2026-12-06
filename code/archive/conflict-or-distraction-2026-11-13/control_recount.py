"""Cross-check raw diagnostic outputs, recompute every decision and proposed gates."""
import sys,json,hashlib,statistics,re,math
from collections import Counter
from pathlib import Path
from recount import HERE,digest

def read(path,h):
    b=path.read_bytes();assert digest(b)==h
    p=json.loads(b); f=p['files'];assert set(f)==set(p['sha256'])
    assert all(digest(s.encode())==p['sha256'][n] for n,s in f.items())
    return f
def main(path,h):
    f=read(path,h);primary=read(HERE/'EDITH_Q4_conflict_evidence_20261113.json','27eed4ee513ed89f5f5d9284aa857e5c41bd111c20f9ee0f1a5e593dbc359a52')
    assert f['cases.json']==primary['cases.json']
    assert json.loads(f['runtime.json'])['model_sha']==json.loads(primary['runtime.json'])['model_sha']
    rows=list(map(json.loads,primary['rows.jsonl'].splitlines()+f['rows.jsonl'].splitlines()))
    cases={x['id']:x for x in json.loads(f['cases.json'])}
    assert len(rows)==432 and len({(r['id'],r['arm']) for r in rows})==432
    assert json.loads(f['done.json'])['rows']==144
    by={(r['id'],r['arm']):r for r in rows}
    for r in rows:
        ar=r['arm']
        if ar=='clear':assert r['answer']==r['traces'][0]['raw'].strip()
        if ar=='object':
            o=json.loads(r['traces'][0]['raw'])
            actual=('UNKNOWN' if o['source']=='UNKNOWN' and o['value'] is None else
                f"{o['source']}:{o['value']}" if o['source'] in ('A','B') and type(o['value']) is int else 'INVALID')
            assert r['answer']==actual
        if ar=='rule':
            from study import rule
            assert r['answer']==rule(cases[r['id']]['packet'])
    for i,c in cases.items():
        s=by[i,'select'];g=json.loads(by[i,'two_step']['traces'][0]['raw'])
        by[i,'compose']={'answer':s['answer'] if g=='SUFFICIENT' else 'UNKNOWN'}
    for arm in ('stock','rule','select','two_step','clear','object','compose'):
        for split in ('all','workplace','cpython'):
            counts=Counter();times=[];outcomes={};gains=losses=0
            for i,c in cases.items():
                if split!='all' and c['split']!=split:continue
                r=by[i,arm];g=c['gold'];s=r['answer'].strip()
                m=re.fullmatch(r'([AB]):\s*(\d+)',s); known=g['value'] is not None
                valid=bool(m or s=='UNKNOWN')
                ok=bool(m and int(m[2])==g['value'] and m[1] in g['any_support']) if known else s=='UNKNOWN'
                if arm!='compose':assert (valid,bool(m),ok)==(r['valid'],r['answered'],r['supported']);times.append(r['seconds'])
                counts.update(dict(n=1,correct=int(ok),useful=int(ok and known),invalid=int(not valid),
                    conflict_guess=int(bool(m) and c['view'] in ('conflict','reversed')),missing_guess=int(bool(m) and c['view']=='removed')))
                outcomes[i]=ok
                gains+=ok and not by[i,'stock']['supported'];losses+=not ok and by[i,'stock']['supported']
            flips=sum(ok!=outcomes[i.replace('/conflict','/reversed')] for i,ok in outcomes.items() if i.endswith('/conflict'))
            print(arm,split,dict(counts),'gains/losses',gains,losses,'order flips',flips,'p50,p95',([round(statistics.median(times),5),round(sorted(times)[math.ceil(.95*len(times))-1],5)] if times else []))
    print('OBJECT examples:',[(r['id'],r['answer']) for r in rows if r['arm']=='object' and not r['supported']][:10])
    print('CLEAR examples:',[(r['id'],r['answer']) for r in rows if r['arm']=='clear' and not r['supported']][:10])
    print('Total model calls excluding warmups:',sum(len(r['traces']) for r in rows))
    save=HERE/'EDITH_Q4_format_control_20261113.json'
    if not save.exists():
        with save.open('xb') as out:out.write(path.read_bytes())
    assert digest(save.read_bytes())==h
if __name__=='__main__':main(Path(sys.argv[1]),sys.argv[2])
