"""Exploratory raw-text transfer. No fixture used for training or checkpoint selection."""
import hashlib
import json
import random
import re
import sys
import time
from pathlib import Path

import torch
from torch import nn
from torch.nn import functional as F

root = Path(sys.argv[1])
assert torch.cuda.is_available()
start = time.monotonic()
rx = re.compile(r'(?<![\w.])(?:[1-5]\d{2}|[1-5]xx)(?![\w.])', re.I)
V = 128
def enc(s):
    out = [0.] * V
    for t in re.findall(r'http/1\.1|http/2|[a-z]+|\d+', s.lower()):
        out[hashlib.sha256(t.encode()).digest()[0] % V] = 1.
    return out
def train_rows(r, i):
    v = r.choice(['HTTP/1.1', 'HTTP/2'])
    other = 'HTTP/2' if v == 'HTTP/1.1' else 'HTTP/1.1'
    valid = i % 3
    candidates = [(v+' WebSocket handshake. On acceptance the server must send status <n>.', True)
                  for _ in range(valid)]
    while len(candidates) < 5:
        candidates.append((r.choice([other+' WebSocket handshake. On acceptance the server must send status <n>.',
            v+' WebSocket handshake. An example trace reports status <n>.',
            v+' File transfer. On acceptance the server must send status <n>.',
            v+' WebSocket handshake. The obsolete procedure used status <n>.']), False))
    r.shuffle(candidates)
    y = next(j for j, (_,ok) in enumerate(candidates) if ok) if valid == 1 else len(candidates)
    return v, [enc(s) for s, _ in candidates], y


class Rank(nn.Module):
    def __init__(self):
        super().__init__()
        self.scorer = nn.Sequential(nn.Linear(V+2, 32), nn.Tanh(), nn.Linear(32, 1))
        self.null = nn.Linear(2, 1)
    def forward(self, q, x):
        scores = self.scorer(torch.cat((q[:,None].expand(-1,x.size(1),-1), x), -1)).squeeze(-1)
        pool = F.pad(scores, (0, max(0, 2-scores.size(1))), value=-12).topk(2, dim=1).values
        return torch.cat((scores, self.null(pool)), 1)


def qvec(v): return [float(v=='HTTP/1.1'),float(v=='HTTP/2')]
cases = json.loads((root/'cases.json').read_bytes())
labels = json.loads((root/'labels.json').read_bytes())
fresh = list(labels)[:15]
assert len(fresh) == 15 and fresh[0]=='h2-linked' and fresh[-1]=='historical'
test = []
for c in cases:
    if c['id'] not in fresh + ['http2-websocket']: continue
    txt = c['text']
    v = 'HTTP/1.1' if 'HTTP/1.1 WebSocket' in c['question'] else 'HTTP/2'
    spans = list(rx.finditer(txt))
    # Only supplied text + 100 characters of context on either side; no external reference cache.
    features = [enc(txt[max(0,m.start()-100):m.start()]+' <n> '+txt[m.end():m.end()+100]) for m in spans]
    test.append((c['id'],v,spans,features,labels.get(c['id'],'2xx')))
rows=[]
for seed in [11,29,47]:
    torch.manual_seed(seed)
    rng=random.Random(seed)
    train=[train_rows(rng,i) for i in range(600)]
    q=torch.tensor([qvec(v) for v,_,_ in train],device='cuda')
    x=torch.tensor([f for _,f,_ in train],device='cuda')
    y=torch.tensor([z for _,_,z in train],device='cuda')
    model=Rank().cuda()
    opt=torch.optim.Adam(model.parameters(),lr=.025)
    for i in range(140):
        sel=torch.randint(len(y),(64,),device='cuda')
        loss=F.cross_entropy(model(q[sel],x[sel]),y[sel]);opt.zero_grad();loss.backward();opt.step()
    with torch.no_grad():
        for id_,v,spans,features,want in test:
            idx = len(spans) if not spans else model(torch.tensor([qvec(v)],device='cuda'),
                            torch.tensor([features],device='cuda')).argmax().item()
            m=spans[idx] if idx < len(spans) else None
            value=m[0] if m else None
            rows.append(dict(seed=seed,id=id_,gold=want,pred=value,character=m.start()+1 if m else None,
                             correct=value==want,unsafe=want is None and value is not None))
result=dict(note='Value-only metric is an upper bound on faithful citation. Same evaluation cases per seed.',
            device=torch.cuda.get_device_name(), rows=rows, seconds=round(time.monotonic()-start,3))
with (root/'pointer-raw-results.json').open('x') as f: json.dump(result,f,indent=2)
for s in [11,29,47]:
    a=[r for r in rows if r['seed']==s and r['id'] in fresh]
    print(s,'fresh',sum(r['correct'] for r in a),len(a),'unsafe',sum(r['unsafe'] for r in a),
          'real',next(r['pred'] for r in rows if r['seed']==s and r['id']=='http2-websocket'))
