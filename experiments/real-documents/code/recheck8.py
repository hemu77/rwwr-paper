"""Second count of the stronger prompts, written separately: imports only the request builder. python recheck8.py RAW reader..."""
import json,sys,re,hashlib
import core8 as G
def rid(p):return hashlib.sha256(json.dumps(p,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()[:24]
def n(s):return ' '+' '.join(re.findall(r'[0-9]+(?:\.[0-9]+)*|[^\W\d_]+',s.lower()))+' '
for r in sys.argv[2:]:
    R={};T={}
    for l in open(f'{sys.argv[1]}/{r}.jsonl',encoding='utf8'):x=json.loads(l);assert x['id'] not in R;R[x['id']]=x
    assert len(R)==1164
    for d in json.load(open('docs.json')):
        cur=n('\n'.join(d['current']))
        for q in d['questions']:
            k='stated' if 'gold' in q else q['kind']
            for p,a in G.ARMS:
                x=R[rid(G.answer(d,q,p,a))]
                try:v=json.loads(x['raw'])['answer'].strip() or None if x['stop']=='stop' else None
                except Exception:v=None
                for c in(0,1):
                    if v is None:ok=0
                    else:
                        unk=n(v).strip() in('','unknown') or (c and n(v) not in cur)
                        if 'gold' not in q:ok=int(bool(unk))
                        elif unk:ok=0
                        else:
                            w,g=n(v),n(q['gold']);rest=w.replace(g,' ',1).split() if g in w else None
                            ok=int(rest is not None and len(rest)<=6 and all(not z[0].isdigit() for z in rest))
                    m=T.setdefault(p+'-'+a+('+check' if c else ''),{});m[k]=m.get(k,0)+ok
    print(r,json.dumps(T))
