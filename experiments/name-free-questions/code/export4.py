"""Outcome digits (as in the confirmation test) per pair for both grammar arms, strict reading. python export4.py RAW reader..."""
import json,sys,core2 as D,core4 as F,score as S
I=json.load(open('items2.json'));J,L=F.jobs(I);B={(p,c,v,k):j for p,c,v,k,j in L}
def cl(it,v,k,a):
    _,g,arch,cur,gone=D.records(it,v)
    if a is None:return 6
    if a==(g[k] or 'UNKNOWN'):return 0
    if a=='UNKNOWN':return 5
    if a==it['values'][arch][k]:return 1
    if 1-k!=gone and a==it['values'][cur][1-k]:return 2
    return 3 if a==it['values'][arch][1-k] else 4
for r in sys.argv[2:]:
    Q={}
    for l in open(f'{sys.argv[1]}/{r}.jsonl',encoding='utf8'):
        x=json.loads(l);assert x['id'] not in Q;Q[x['id']]=x
    assert set(Q)=={j['id'] for j in J}
    for c in F.COND:print(r,c,' '.join(''.join(str(cl(it,v,k,S.parse(Q[B[it['id'],c,v,k]]['raw'],Q[B[it['id'],c,v,k]]['stop'],False))) for v in D.VIEWS for k in(0,1)) for it in I))
print('END')
