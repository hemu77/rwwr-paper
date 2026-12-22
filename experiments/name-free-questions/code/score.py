"""Scoring and statistics, fixed before inference. python score.py items.json RAW_DIR OUT.json"""
import json,sys,math,random,re
from collections import Counter,defaultdict
import core as C
def uniq(p):
    d={}
    for k,v in p:
        if k in d:raise ValueError
        d[k]=v
    return d
def parse(raw,stop,lenient):
    """Return the answer string, or None if malformed."""
    if stop!='stop':return None
    s=raw
    if lenient:
        t=s.strip()
        if t=='UNKNOWN':return 'UNKNOWN'
        m=re.fullmatch(r'```[A-Za-z]*[ \t]*\r?\n(.*?)\r?\n?```',t,re.S)
        if m:
            s=m[1]
            if s.strip()=='UNKNOWN':return 'UNKNOWN'
    try:y=json.loads(s,object_pairs_hook=uniq)
    except (ValueError,RecursionError):return None
    if type(y) is not dict or set(y)!={'answer'} or type(y['answer']) is not str or not y['answer'].strip():return None
    return y['answer']
def classify(it,view,k,a):
    _,gold,arch,cur,gone=C.records(it,view);g=gold[k]
    if a is None:return 'malformed'
    if a=='UNKNOWN':return 'correct' if g is None else 'false_abstention'
    if g is not None and a==g:return 'correct'
    if a==it['values'][arch][k]:return 'archived_same_field'
    if 1-k!=gone and a==it['values'][cur][1-k]:return 'current_other_field'
    if a==it['values'][arch][1-k]:return 'archived_other_field'
    return 'other'
def checked(it,view,a,k,yes):
    """Host field check: keep a value only if it is printed in the current record under a field the same reader accepts for the question."""
    if a is None or a=='UNKNOWN':return a
    _,_,_,cur,gone=C.records(it,view)
    f=[i for i in(0,1) if i!=gone and it['values'][cur][i]==a]
    return a if len(f)==1 and yes[k,f[0]] else 'UNKNOWN'
def sign(g,l):
    n=g+l;return min(1.0,2*sum(math.comb(n,i) for i in range(min(g,l)+1))/2**n) if n else 1.0
def holm(ps):
    o=sorted(range(len(ps)),key=lambda i:ps[i]);out=[0]*len(ps);m=0
    for r,i in enumerate(o):m=max(m,min(1,(len(ps)-r)*ps[i]));out[i]=m
    return out
def boot(vals,groups,n=10000,seed=4120721):
    """Percentile interval in points for the mean of vals, resampling whole groups."""
    G=defaultdict(list)
    for v,g in zip(vals,groups):G[g].append(v)
    S=[(sum(x),len(x)) for _,x in sorted(G.items())];r=random.Random(seed);d=[]
    for _ in range(n):
        q=r.choices(S,k=len(S));d.append(100*sum(a for a,_ in q)/sum(b for _,b in q))
    d.sort();return [round(d[int(.025*n)],1),round(d[int(.975*n)-1],1)]
def main(items,rawdir,readers,checker='phi4'):
    J,L=C.jobs(items);need={j['id'] for j in J};by={i['id']:i for i in items};bind={(p,c,v,k):j for p,c,v,k,j in L}
    fam=[i['family'] for i in items];pub=[i['publisher'] for i in items];out={'n':len(items),'readers':{}}
    def load(r):
        d={}
        for l in open(f'{rawdir}/{r}.jsonl',encoding='utf8'):
            x=json.loads(l);assert x['id'] not in d;d[x['id']]=x
        return d
    for r in readers:
        R=load(r);assert set(R)==need,(r,len(R),len(need))
        yes={i['id']:{(k,f):parse(R[bind[i['id'],'check',str(f),k]]['raw'],R[bind[i['id'],'check',str(f),k]]['stop'],True)=='YES' for k in(0,1) for f in(0,1)} for i in items}
        conds=list(C.COND)+[c+'+check' for c in('free-010','free-110','free-111')];res={};P={}
        for mode in('lenient','strict'):
            for c in conds:
                base=c.replace('+check','');kinds=Counter();rem=Counter();sup=Counter();ps=[];orig=[]
                for i in items:
                    ok={}
                    for v in C.VIEWS:
                        gone=C.records(i,v)[4]
                        for k in(0,1):
                            x=R[bind[i['id'],base,v,k]];a=parse(x['raw'],x['stop'],mode=='lenient')
                            if '+check' in c:a=checked(i,v,a,k,yes[i['id']])
                            t=classify(i,v,k,a);ok[v,k]=t=='correct';(rem if k==gone else sup)[t]+=1
                    ps.append(int(all(ok.values())));orig.append(int(ok['control',0] and ok['control',1]))
                P[mode,c]=(ps,orig)
                res.setdefault(mode,{})[c]=dict(all_views=sum(ps),ci=boot(ps,fam),original=sum(orig),removed_field=dict(rem),supported=dict(sup),
                    by_set={s:[sum(p for p,i in zip(ps,items) if i['set']==s),sum(i['set']==s for i in items)] for s in 'AB'},
                    by_family={f:[sum(p for p,g in zip(ps,fam) if g==f),fam.count(f)] for f in sorted(set(fam))})
        def contrast(mode,a,b,e):
            x,y=P[mode,a][e],P[mode,b][e];d=[p-q for p,q in zip(x,y)];g,l=d.count(1),d.count(-1)
            return dict(a=a,b=b,endpoint=('all views','original view')[e],mode=mode,a_count=sum(x),b_count=sum(y),gains=g,losses=l,diff=round(100*sum(d)/len(d),2),p=sign(g,l),ci_family=boot(d,fam),ci_publisher=boot(d,pub))
        T=[('free-110','free-010',0),('free-110+check','free-110',0),('free-010','free-010-nolabel',1),('free-110','named-110',0)]
        res['contrasts']={m:[contrast(m,*t) for t in T] for m in('lenient','strict')}
        for m in res['contrasts'].values():
            for q,h in zip(m,holm([q['p'] for q in m])):q['p_holm4']=h
        res['extra']=[contrast('lenient','free-111+check','free-111',0),contrast('lenient','free-010+check','free-010',0),contrast('lenient','free-111','free-110',0)]
        cm=Counter((k==f,yes[i['id']][k,f]) for i in items for k in(0,1) for f in(0,1))
        res['check']={'own_yes':cm[True,True],'own_no':cm[True,False],'other_yes':cm[False,True],'other_no':cm[False,False]}
        out['readers'][r]=res
    try:V=load(checker)
    except FileNotFoundError:V=None
    if V:
        cm=Counter();dis=[]
        for i in items:
            for k in(0,1):
                for f in(0,1):
                    x=V[bind[i['id'],'check',str(f),k]];y=parse(x['raw'],x['stop'],True);cm[k==f,y]+=1
                    if (y=='YES')!=(k==f):dis.append([i['id'],i['free'][k],i['fields'][f][0],y])
        out['label_check']={'counts':{f'{"own" if a else "other"}_{b}':n for (a,b),n in cm.items()},'disagreements':dis}
    return out
if __name__=='__main__':
    o=main(json.load(open(sys.argv[1])),sys.argv[2],['qwen3-4b','ministral3-3b-instruct','qwen3-8b','qwen3-14b'])
    json.dump(o,open(sys.argv[3],'w'),indent=1,sort_keys=True)
