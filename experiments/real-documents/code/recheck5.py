"""Second count, written separately: imports only the request builders. python recheck5.py RAW reader..."""
import json,sys,re,hashlib
import core5 as F
def rid(p):return hashlib.sha256(json.dumps(p,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()).hexdigest()[:24]
def n(s):return ' '+' '.join(re.findall(r'[0-9]+(?:\.[0-9]+)*|[^\W\d_]+',s.lower()))+' '
for r in sys.argv[2:]:
    R={}
    for l in open(f'{sys.argv[1]}/{r}.jsonl',encoding='utf8'):x=json.loads(l);R[x['id']]=x
    def say(p):
        x=R[rid(p)]
        try:return json.loads(x['raw'])['answer'].strip() or None if x['stop']=='stop' else None
        except Exception:return None
    T={}
    for d in json.load(open('docs.json')):
        cur=n('\n'.join(d['current']))
        for q in d['questions']:
            def good(a,text):
                if a is None:return 0
                unk=n(a).strip() in('','unknown') or n(a) not in text
                if 'gold' not in q:return int(unk)
                if unk:return 0
                a,g=n(a),n(q['gold'])
                if g not in a:return 0
                rest=(a.replace(g,' ',1)).split();return int(len(rest)<=6 and all(not w[0].isdigit() for w in rest))
            k='stated' if 'gold' in q else q['kind'];res={}
            for arm in('both','hidden'):
                a=say(F.answer(d,q,arm));res[arm]=good(a,cur)
                if a is not None and n(a).strip() and n(a)!=' unknown ' and n(a) in cur and say(F.verify(d,q,a))!='YES':a='UNKNOWN'
                res[arm+'+value']=good(a,cur)
            i=say(F.pick(d,q))
            if i=='NONE':res['line']=int('gold' not in q)
            else:
                t=d['current'][int(i)-1];res['line']=good(say(F.readline(d,q,int(i)-1)),n(t))
            for p,v in res.items():T.setdefault(p,{}).setdefault(k,0);T[p][k]+=v
    print(r,json.dumps(T))
