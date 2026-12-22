"""Confirmation test: requests. Prompts, wording and record layout come unchanged from core.py."""
import random,core as C
VIEWS=('control','current','obsolete','remove','absent')
COND=('free-010','free-110','named-010','named-110')
def records(it,view):
    p,g,arch,cur,gone=C.records(it,'remove' if view=='absent' else view)
    if view=='absent':
        b=it['flags'][1];keep=[i for i in(b,1-b) if i!=gone]
        for r in p:
            if r['status']=='archived':r['text']='\n'.join(C.line(it,i,arch) for i in keep)
    return p,g,arch,cur,gone
def payload(it,view,k,cond):
    kind,arm=cond.split('-');p=[r for r in records(it,view)[0] if arm=='010' or r['status']=='current']
    return {'messages':[{'role':'system','content':C.BASE+C.QUOTE},{'role':'user','content':C.enc({'question':C.question(it,k,kind),'records':p})}],'schema':None}
def jobs(items):
    J={};L=[]
    for it in items:
        for c in COND:
            for v in VIEWS:
                for k in(0,1):
                    p=payload(it,v,k,c);j=C.sha(p)[:24];J[j]=p;L.append((it['id'],c,v,k,j))
    ids=sorted(J);random.Random(41212241).shuffle(ids);return [dict(id=i,**J[i]) for i in ids],L
