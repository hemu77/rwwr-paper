"""Grammar arms on the confirmation pairs: requests. Everything but the grammar comes unchanged from core2.py."""
import random,core as C,core2 as D
COND=('free-011','free-111')
def payload(it,v,k,c):
    p=D.payload(it,v,k,'free-010' if c=='free-011' else 'free-110');return {**p,'schema':C.SCHEMA}
def jobs(items):
    J={};L=[]
    for it in items:
        for c in COND:
            for v in D.VIEWS:
                for k in(0,1):
                    p=payload(it,v,k,c);j=C.sha(p)[:24];J[j]=p;L.append((it['id'],c,v,k,j))
    ids=sorted(J);random.Random(41212271).shuffle(ids);return [dict(id=i,**J[i]) for i in ids],L
