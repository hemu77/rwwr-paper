"""python score5.py RAW OUT reader... Prints compact outcome codes and writes totals."""
import json,sys,random
from collections import defaultdict
import core as C,core5 as F
D=json.load(open('docs.json'))
def flip(net):
    d={0:1.0}
    for v in net:
        if not v:continue
        e=defaultdict(float)
        for k,p in d.items():e[k+v]+=p/2;e[k-v]+=p/2
        d=e
    t=abs(sum(net));return min(1.0,sum(p for k,p in d.items() if abs(k)>=t))
def holm(ps):
    o=[0]*len(ps);m=0
    for r,i in enumerate(sorted(range(len(ps)),key=lambda i:ps[i])):m=max(m,min(1,(len(ps)-r)*ps[i]));o[i]=m
    return o
def boot(rows,n=10000,seed=5120723):
    """rows: publisher -> (sum of differences, questions)"""
    S=[v for _,v in sorted(rows.items())];r=random.Random(seed);d=[]
    for _ in range(n):
        q=r.choices(S,k=len(S));b=sum(x[1] for x in q);d.append(100*sum(x[0] for x in q)/b if b else 0)
    d.sort();return [round(d[int(.025*n)],1),round(d[int(.975*n)-1],1)]
def outcome(a,d,q,check):
    """R right value, U unknown, A archived value, W other value, M malformed"""
    if a is None:return 'M'
    if F.unknown(a):return 'U'
    if check and not F.printed(a,'\n'.join(d['current'])):return 'U'
    if 'gold' in q and F.right(a,q['gold']):return 'R'
    if 'old' in q and F.right(a,q['old']):return 'A'
    return 'W'
def reader(raw,r):
    X={x['id']:x for x in map(json.loads,open(f'{raw}/{r}.jsonl',encoding='utf8'))};g=lambda p:F.parse(X[C.sha(p)[:24]]['raw'],X[C.sha(p)[:24]]['stop']);O={}
    for d in D:
        cur='\n'.join(d['current'])
        for q in d['questions']:
            o={}
            for arm in('both','hidden'):
                a=g(F.answer(d,q,arm));o[arm]=outcome(a,d,q,0);o[arm+'+check']=c=outcome(a,d,q,1)
                o[arm+'+value']='U' if c in'RAW' and g(F.verify(d,q,a))!='YES' else c
            i=g(F.pick(d,q))
            if i is None:o['line']='M'
            elif i=='NONE':o['line']='U'
            else:
                a=g(F.readline(d,q,int(i)-1));o['line']=outcome(a,{'current':[d['current'][int(i)-1]]},q,1)
            O[q['k']]=o
    return O
GR={'stated':('changed','kept','new'),'changed':('changed',),'kept':('kept',),'new':('new',),'removed':('removed',),'never':('never',),'all':('changed','kept','new','removed','never')}
def ok(o,q):return o==('R' if 'gold' in q else 'U')
def totals(O):
    Q=[(d,q) for d in D for q in d['questions']];P=list(next(iter(O.values())));T={p:{g:sum(ok(O[q['k']][p],q) for _,q in Q if q['kind'] in ks) for g,ks in GR.items()} for p in P}
    for p in P:T[p]['archived_removed']=sum(O[q['k']][p]=='A' for _,q in Q if q['kind']=='removed');T[p]['archived_changed']=sum(O[q['k']][p]=='A' for _,q in Q if q['kind']=='changed')
    def con(a,b,g):
        R=defaultdict(lambda:[0,0]);gn=ls=0
        for d,q in Q:
            if q['kind'] in GR[g]:x=ok(O[q['k']][a],q)-ok(O[q['k']][b],q);gn+=x>0;ls+=x<0;R[d['publisher']][0]+=x;R[d['publisher']][1]+=1
        n=sum(v[1] for v in R.values());return dict(contrast=f'{a} - {b}, {g}',a=T[a][g],b=T[b][g],n=n,gains=gn,losses=ls,points=round(100*(gn-ls)/n,2),p=flip([v[0] for v in R.values()]),ci=boot(R))
    pl=[con('both+check','hidden+check',g) for g in('removed','never','stated')]
    for c,h in zip(pl,holm([c['p'] for c in pl])):c['p_holm']=h
    ex=[con('both+check','hidden+check','all'),con('hidden+value','hidden+check','all'),con('both+value','both+check','all'),con('line','hidden+check','all'),con('line','both+check','all'),con('hidden','both','changed'),con('hidden','both','removed'),con('hidden','both','all'),con('both+check','both','all')]
    return dict(totals=T,planned=pl,exploratory=ex)
if __name__=='__main__':
    out={}
    for r in sys.argv[3:]:
        O=reader(sys.argv[1],r);out[r]=totals(O);P=list(next(iter(O.values())))
        for p in P:print(r,p,''.join(O[q['k']][p] for d in D for q in d['questions']))
    json.dump(out,open(sys.argv[2],'w'),indent=1);print('END')
