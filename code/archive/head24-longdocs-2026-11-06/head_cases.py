import random,re

def pack(q):
    return "<|im_start|>system\nUse only the supplied evidence. Return just the requested value or label. No commentary.<|im_end|>\n<|im_start|>user\n"+q+"<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
def cases(previous):
    rep=[]
    for r in previous:
        if r['family']=='pair':
            a,b=map(str,r['answer'].split(':'));rep.append(dict(id='old-'+r['id'],q=r['q'],ans=r['answer'],cat='pair',pair=[a,b],sep=':'))
    assert len(rep)==4
    def gen(seed,n):
        rng=random.Random(seed);out=[]
        for i in range(n):
            a,b=map(str,rng.sample(range(101,998),2));sep,word=[(':','colon'),(',','comma'),('|','vertical bar'),('/','slash')][i%4]
            names=rng.sample(['Ridge','Mesa','Jetty','Rook','Cove','Ash'],2);u,v=names
            rev=(i//4+i%2)%2==0
            ab=[b,a] if rev else [a,b]; order=f'{v} then {u}' if rev else f'{u} then {v}'
            q=f"Record {u} has {a} units; record {v} has {b} units. Return {order} as two integers separated by a {word}, no spaces."
            out.append(dict(id=f'p{i:02}',q=q,ans=sep.join(ab),cat='pair',pair=ab,sep=sep))
        for j in range(4):
            a,b=map(str,rng.sample(range(101,998),2))
            q,ans=[(f"Signed balance {a}; forecast {b}. Return signed balance.",a),(f"Code from {a} crates is {b}. Give the code.",b),(f"Concatenate digits {a} then {b}, deliberately with no delimiter.",a+b),(f"Copy the exact label X:{a}.",f'X:{a}')][j]
            out.append(dict(id=f'control{j}',q=q,ans=ans,cat='control'))
        return out
    dis=rep+gen(806112,4);val=gen(630771,16)
    assert len(dis)==12 and len(val)==20 and not {r['q'] for r in dis}&{r['q'] for r in val}
    return dis,val
def classify(row,raw,finish):
    t=raw.strip()
    if finish!='stop':return 'nonterminal'
    if t==row['ans']:return 'exact'
    if row['cat']=='pair':
        a,b=row['pair'];sep=row['sep']
        if t==a+b:return 'joined'
        if t==b+sep+a:return 'reversed'
        if re.fullmatch(re.escape(a)+r'\D+'+re.escape(b),t):return 'other_separator'
    return 'other'
