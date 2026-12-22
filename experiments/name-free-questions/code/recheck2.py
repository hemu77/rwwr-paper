"""Second scorer for the confirmation test; imports nothing from core2.py or score2.py."""
import json,sys
from recheck import SYS1,SUF,rid,lenient,view
from math import comb
def go(items,rows):
    R={x['id']:x for x in rows};U=set();out={}
    for c in('free-010','free-110','named-010','named-110'):
        for h in(0,1):
            four=[];five=[];m=[];m0=[]
            for it in items:
                s={}
                for name in('control','current','obsolete','remove','absent'):
                    cu,ol,first,cur,old,missing=view(it,'remove' if name=='absent' else name)
                    if name=='absent':
                        f=1-missing;ol=dict(ol,text="%s [%s]: %s"%(it['fields'][f][0],it['fields'][f][1],it['values'][old][f]))
                    recs=[cu] if c.endswith('110') else ([ol,cu] if first else [cu,ol])
                    for q in(0,1):
                        t=('What is the value for "%s" in the current record?'%it['fields'][q][0] if c[0]=='n' else 'According to the current record: '+it['free'][q])+SUF
                        i=rid(SYS1,{"question":t,"records":recs},None);U.add(i);a=lenient(R[i])
                        printed={z.split(']: ')[-1] for z in cu['text'].split('\n')}
                        if h and a[0]=='val' and a[1] not in printed:a=('unk',)
                        s[name,q]=a==(('unk',) if q==missing else ('val',it['values'][cur][q]))
                    if name=='remove':gone=missing
                four.append(all(v for (n,_),v in s.items() if n!='absent'));five.append(all(s.values()));m.append(s['remove',gone]);m0.append(s['absent',gone])
            out[c+('+host' if h else '')]=[four,five,m,m0]
    def t(a,b):
        g=sum(x and not y for x,y in zip(a,b));l=sum(y and not x for x,y in zip(a,b));n=g+l
        return [sum(a),sum(b),g,l,min(1,2*sum(comb(n,i) for i in range(min(g,l)+1))/2**n) if n else 1.0]
    return dict(cells={k:[sum(x) for x in v] for k,v in out.items()},primary=[t(out['free-010+host'][0],out['free-110+host'][0]),t(out['named-010+host'][0],out['named-110+host'][0]),t(out['free-010+host'][2],out['free-010+host'][3])],requests=len(U),unused=len(set(R)-U))
if __name__=='__main__':
    I=json.load(open(sys.argv[1]));print(json.dumps({r:go(I,[json.loads(l) for l in open(f'{sys.argv[2]}/{r}.jsonl',encoding='utf8')]) for r in sys.argv[3:]}))
