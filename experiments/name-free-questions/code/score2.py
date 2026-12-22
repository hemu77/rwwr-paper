"""Scoring of the confirmation test, fixed before inference. python score2.py items2.json RAW OUT.json reader..."""
import json,sys
from collections import Counter
import core2 as D,score as S
FOUR=D.VIEWS[:4]
def host(it,v,a):
    """Provenance check: keep an answer only if it equals a value printed in the current record; otherwise UNKNOWN."""
    if a in(None,'UNKNOWN'):return a
    _,_,_,cur,gone=D.records(it,v)
    return a if a in [it['values'][cur][i] for i in(0,1) if i!=gone] else 'UNKNOWN'
def main(items,raw,readers):
    J,L=D.jobs(items);need={j['id'] for j in J};B={(p,c,v,k):j for p,c,v,k,j in L};fam=[i['family'] for i in items];pub=[i['publisher'] for i in items];out={'n':len(items),'requests':len(need),'readers':{}}
    for r in readers:
        R={}
        for l in open(f'{raw}/{r}.jsonl',encoding='utf8'):
            x=json.loads(l);assert x['id'] not in R;R[x['id']]=x
        assert set(R)==need,(r,len(R),len(need));o={}
        for mode in('lenient','strict'):
            T={};res={}
            for c in D.COND:
                for h in('','+host'):
                    ok=[];kinds={v:Counter() for v in D.VIEWS};sup=Counter()
                    for it in items:
                        t={}
                        for v in D.VIEWS:
                            _,g,arch,cur,gone=D.records(it,v)
                            for k in(0,1):
                                x=R[B[it['id'],c,v,k]];a=S.parse(x['raw'],x['stop'],mode=='lenient')
                                if h:a=host(it,v,a)
                                w=g[k] or 'UNKNOWN';t[v,k]=a==w
                                kind='correct' if a==w else 'malformed' if a is None else 'false_abstention' if a=='UNKNOWN' else 'archived_same_field' if a==it['values'][arch][k] else 'current_other_field' if 1-k!=gone and a==it['values'][cur][1-k] else 'other'
                                if k==gone:kinds[v][kind]+=1
                                else:sup[kind]+=1
                        gone=D.records(it,'remove')[4]
                        ok.append(dict(four=all(t[v,k] for v in FOUR for k in(0,1)),five=all(t.values()),miss=t['remove',gone],miss0=t['absent',gone]))
                    T[c+h]=ok;res[c+h]=dict(four=sum(x['four'] for x in ok),ci=S.boot([int(x['four']) for x in ok],fam),five=sum(x['five'] for x in ok),missing_archive_has_field=dict(kinds['remove']),missing_both=dict(kinds['absent']),supported=dict(sup))
            def con(a,ka,b,kb):
                d=[int(x[ka])-int(y[kb]) for x,y in zip(T[a],T[b])];g,l=d.count(1),d.count(-1)
                return dict(a=f'{a} {ka}',b=f'{b} {kb}',a_count=sum(x[ka] for x in T[a]),b_count=sum(y[kb] for y in T[b]),gains=g,losses=l,diff=round(100*sum(d)/len(d),2),p=S.sign(g,l),ci_family=S.boot(d,fam),ci_publisher=S.boot(d,pub))
            P=[con('free-010+host','four','free-110+host','four'),con('named-010+host','four','named-110+host','four'),con('free-010+host','miss','free-010+host','miss0')]
            for q,h in zip(P,S.holm([q['p'] for q in P])):q['p_holm3']=h
            o[mode]=dict(cells=res,primary=P,secondary=[con('free-010+host','five','free-110+host','five'),con('named-010+host','five','named-110+host','five'),con('named-010+host','miss','named-010+host','miss0'),con('free-010+host','four','free-010','four'),con('free-110+host','four','free-110','four')])
        out['readers'][r]=o
    return out
if __name__=='__main__':json.dump(main(json.load(open(sys.argv[1])),sys.argv[2],sys.argv[4:]),open(sys.argv[3],'w'),indent=1,sort_keys=True)
