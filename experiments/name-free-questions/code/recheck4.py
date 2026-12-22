"""Second count for the grammar arms; imports nothing from core4.py, export4.py or the scorers. python recheck4.py RAW reader...
Prints per reader and arm (both, hidden): passes over four views, over five views, both-fields views, malformed replies, all with the answer check."""
import json,sys
from core2 import payload
from core import sha,SCHEMA
V=('control','current','obsolete','remove','absent')
for r in sys.argv[2:]:
    R={}
    for l in open(f'{sys.argv[1]}/{r}.jsonl',encoding='utf8'):x=json.loads(l);R[x['id']]=x
    o=[]
    for arm in('010','110'):
        t=[0]*4
        for it in json.load(open('items2.json')):
            a,b,c,d=it['flags'];gone=b^d;ok=[]
            for v in V:
                cur=3 if v=='current' else 2;hold=[i for i in(0,1) if not(v in('remove','absent') and i==gone)];g=True
                for k in(0,1):
                    q=payload(it,v,k,'free-'+arm);q['schema']=SCHEMA;x=R[sha(q)[:24]];printed={it['values'][cur][i] for i in hold}
                    try:
                        y=json.loads(x['raw']);y=y['answer'] if x['stop']=='stop' and list(y)==['answer'] and isinstance(y['answer'],str) else None
                    except ValueError:y=None
                    if y is None:t[3]+=1
                    elif y not in printed:y='UNKNOWN'
                    g&=y==(it['values'][cur][k] if k in hold else 'UNKNOWN')
                ok.append(g)
            t[0]+=all(ok[:4]);t[1]+=all(ok);t[2]+=all(ok[:3])
        o.append(t)
    print(r,o)
