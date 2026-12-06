"""Masked sequential evidence pointer. Training generator is independent of the blind author."""
import collections
import hashlib
import math
import random
import re
from functools import lru_cache

import torch
from torch import nn

SEEDS = (17, 29, 43)
STOP = set("what which is the to are from as of in for it its this a an and at with by on or please".split())

@lru_cache(16000)
def tokens(s):
    return [x for x in re.findall(r"[a-z]+(?:[-_/][a-z0-9]+)*|[0-9]+(?:[.:-][0-9]+)*", s.casefold()) if x not in STOP]

def identifiers(s):
    return set(x.lower() for x in re.findall(r"\b(?=[\w/-]*\d)[a-zA-Z][a-zA-Z0-9/_-]+\b", s))

def features(q, texts, prev=""):
    corpus = [collections.Counter(tokens(s)) for s in texts]
    mean = sum(sum(c.values()) for c in corpus)/len(corpus) or 1
    def bm(query, c):
        return sum(math.log(1+(len(corpus)-df+.5)/(df+.5))*c[t]*2.2/(c[t]+1.2*(.25+.75*sum(c.values())/mean))
                   for t in set(tokens(query)) if c[t] for df in [sum(bool(d[t]) for d in corpus)])
    return [[bm(q,c), bm(prev,c), len(identifiers(q)&identifiers(s)), len(identifiers(prev)&identifiers(s)),
             len(set(tokens(q))&set(c))/max(1,len(set(tokens(q)))), min(len(tokens(s)),100)/100] for c,s in zip(corpus,texts)]

def lexical(q, text, linked):
    selected=[]
    for _ in range(3):
        f=features(q,text," ".join(text[i] for i in selected))
        selected.append(max((i for i in range(len(text)) if i not in selected),
                            key=lambda i:f[i][0]+(3*f[i][2]+2*f[i][3]+.2*f[i][1] if linked else 0)))
    return selected

@lru_cache(16000)
def words(s):
    return ([1+int.from_bytes(hashlib.blake2s(w.encode(),digest_size=2).digest(),"little")%1023 for w in tokens(s)][:70] or [0])

def batch(q, texts, prev):
    rows=[words(q),words(prev)]+[words(s) for s in texts]
    return [r+[0]*(70-len(r)) for r in rows], features(q,texts,prev)

class Pointer(nn.Module):
    def __init__(self):
        super().__init__()
        self.emb=nn.Embedding(1024,24,padding_idx=0)
        self.score=nn.Sequential(nn.Linear(24*3+6,48),nn.Tanh(),nn.Linear(48,1))
    def forward(self,ids,f):
        z=self.emb(ids).sum(2)/ids.ne(0).sum(2).clamp(min=1).unsqueeze(-1)
        docs=z[:,2:]
        return self.score(torch.cat((docs,docs*z[:,:1],docs*z[:,1:2],f),-1)).squeeze(-1)

def synth(r):
    tag,other,key,old=[f"{p}-{r.randrange(101,999)}" for p in ("lot","lot","ref","ref")]
    noun,field,alt=r.choice([("inventory","audited count","estimated count"),("dispatch","departure clearance","arrival request"),
        ("protocol","binding restriction","suggested practice"),("ledger","settled amount","proposed amount"),
        ("worksheet","corrected cell","uncorrected cell"),("operation","execution receipt","approval request")])
    value=r.randrange(13,987)
    q=r.choice([f"Find the {field} for {tag} in the {noun}.",f"For {tag} which {field} can the {noun} support?"])
    x=[r.choice([f"Current index of {noun} {tag}: authoritative entry {key}.",
                  f"The latest register for {tag} delegates its {field} to {key}."]),
       r.choice([f"Signed entry {key}: {field} = {value}.",f"{key} | finalized | {field}: {value}."]),
       f"Superseded copy {old}: {field} {value+5} for {tag}.",f"{noun} {other}: current pointer {old}.",
       f"Unverified draft {key}: {alt} {value+1}.",f"Proposed {field} for {tag}: {value-3}; no final evidence."]
    order=r.sample(range(6),6);t=[x[i] for i in order]
    return q,t,order.index(0),order.index(1)

def fit(out):
    r=random.Random(8203); xs=[];fs=[]; ys=[]; masks=[]
    for _ in range(600):
        q,t,a,b=synth(r)
        for prev,target in [(None,a),(a,b)]:
            x,f=batch(q,t,"" if prev is None else t[prev]);xs.append(x);fs.append(f);ys.append(target)
            masks.append([i==prev for i in range(6)])
    x,f,y,m=[torch.tensor(v,device="cuda") for v in (xs,fs,ys,masks)]
    nets={}
    for seed in SEEDS:
        torch.manual_seed(seed);net=Pointer().cuda();opt=torch.optim.AdamW(net.parameters(),lr=.004)
        for _ in range(160):
            ix=torch.randint(len(y),(64,),device="cuda")
            loss=nn.functional.cross_entropy(net(x[ix],f[ix]).masked_fill(m[ix],-1e5),y[ix])
            opt.zero_grad();loss.backward();opt.step()
        torch.save(net.state_dict(),out/f"pointer-{seed}.pt");nets[seed]=net.eval()
    return nets

@torch.inference_mode()
def neural(net,q,t):
    chosen=[]
    for _ in range(3):
        x,f=batch(q,t," ".join(t[i] for i in chosen))
        logits=net(torch.tensor([x],device="cuda"),torch.tensor([f],device="cuda"))[0]
        if chosen: logits[chosen]=-1e5
        chosen.append(int(logits.argmax()))
    return chosen
