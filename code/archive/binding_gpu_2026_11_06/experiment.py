"""Offline counter-to-source ranking pilot. NumPy on CPU / identical operations via CuPy on CUDA."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import random
import re
import time

import numpy as np


ROOT = Path(__file__).resolve().parent
ROLES = ({"actual", "actuals", "realized", "observed"}, {"forecast", "forecasted", "projected"})
NUMBER = re.compile(r"(?<![\w.$+-])(?:\d{1,3}(?:,\d{3})+|\d+)(?![\w.,%]|\.\d)")
WORDS = re.compile(r"[a-z]+")
LIMIT = 48


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def examples(seed, count):
    """Training-only random grammars; no transfer files or IDs are referenced."""
    rng = random.Random(seed)
    for _ in range(count):
        f = rng.randrange(2)
        target = ("actual", "forecast")[f]
        a,b = rng.sample(range(101, 9999), 2)
        ka,kb = rng.sample(["K","W","J","M","R","T"],2)
        fields = [(ka,rng.choice(sorted(ROLES[0])),a),(kb,rng.choice(sorted(ROLES[1])),b)]
        rng.shuffle(fields)
        legend = "; ".join(f"{k} means {r}" for k,r,_ in fields)
        if rng.randrange(2):
            fields.reverse()
        style = rng.randrange(6)
        if style == 0:
            doc = "\n".join(f"{r}: {v}" for _,r,v in fields)
        elif style == 1:
            doc = " | ".join(r for _,r,_ in fields)+"\n"+" | ".join(str(v) for _,_,v in fields)
        else:
            doc = "\n".join((f"Card {k}\nCount: {v}" if style==3 else f"{k}: {v}") for k,_,v in fields)
            if style != 5:
                doc = (legend+"\n"+doc if style==4 else doc+"\n"+legend)
        yield doc, target, "unknown" if style==5 else str((a,b)[f])


def candidates(doc, field):
    """Feature extraction sees question role and text only. Numerical magnitude/fixture ID are not features."""
    lines = doc.casefold().splitlines()
    seek,other = (ROLES if field=="actual" else ROLES[::-1])
    assert field in ("actual","forecast")
    rows, values, spans = [], [], []
    alias = {}
    for k,role in re.findall(r"\b([a-z]{1,8})\s+(?:means|stands for|denotes)\s+([a-z]+)\b",doc.casefold()):
        alias.setdefault(k,set()).add(role)
    offset=0
    for i,line0 in enumerate(doc.splitlines(keepends=True)):
        line=line0.casefold()
        hits=list(NUMBER.finditer(line0))
        for j,m in enumerate(hits):
            before,after=line[:m.start()],line[m.end():]
            local=set(WORDS.findall(line))
            prev=set(WORDS.findall(lines[i-1])) if i else set()
            head=[set(WORDS.findall(h)) for h in re.split(r"\s*[|\t,;]\s*",lines[i-1])] if i else []
            cell = re.split(r"[|\t,;]",before)[-1]
            tail = re.split(r"[|\t,;]",after)[0]
            col = head[j+(len(head)-len(hits))] if head and len(head) in (len(hits),len(hits)+1) else set()
            evidence = [local,prev,set(WORDS.findall(cell)),set(WORDS.findall(tail)),col,
                        set().union(*(alias.get(k,set()) for k in local)),
                        set().union(*(alias.get(k,set()) for k in prev))]
            rows.append([0.,1.]+[float(bool(e & group)) for e in evidence for group in (seek,other)])
            values.append(str(int(m[0].replace(",",""))))
            spans.append((offset+m.start(),offset+m.end()))
        offset += len(line0)
    # A deliberately bounded reader. Do not truncate a long source and claim its answer.
    if len(values)>LIMIT:
        rows,values,spans=[],[],[]
    rows.append([1.,1.]+[0.]*14)
    return np.asarray(rows,np.float32),values+["unknown"],spans+[None]


def train(seed, xp, n, epochs):
    rng=np.random.default_rng(seed)
    feats=np.zeros((n,4,16),np.float32)
    mask=np.zeros((n,4),bool)
    targets=np.zeros(n,np.int32)
    for i,(doc,field,gold) in enumerate(examples(seed,n)):
        x,v,_=candidates(doc,field)
        assert len(v)<=4 and v.count(gold)==1
        feats[i,:len(v)] = x
        mask[i,:len(v)] = True
        targets[i]=v.index(gold)
    feats,mask,targets=map(xp.asarray,(feats,mask,targets))
    w=xp.asarray(rng.normal(0,.18,(16,32)).astype("f"))
    v=xp.asarray(rng.normal(0,.18,32).astype("f"))
    for _ in range(epochs):
        for ids in np.array_split(rng.permutation(n),max(1,n//64)):
            ids=xp.asarray(ids)
            x=feats[ids]
            h=xp.tanh(x@w)
            z=xp.where(mask[ids],h@v,-1e6)
            p=xp.exp(z-z.max(1,keepdims=True))
            p/=p.sum(1,keepdims=True)
            p[xp.arange(len(ids)),targets[ids]]-=1.
            p/=len(ids)
            dw=x.reshape(-1,16).T @ ((p[:,:,None]*v)*(1-h*h)).reshape(-1,32)
            dv=h.reshape(-1,32).T@p.reshape(-1)
            w-=.12*dw
            v-=.12*dv
    return w,v


def run():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--device",choices=("cpu","cuda"),required=True)
    p.add_argument("--inputs",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--seed",type=int,default=1701)
    args=p.parse_args()
    if args.out.exists(): p.error("refusing to overwrite results")
    xs=[json.loads(s) for s in args.inputs.read_text(encoding="utf8").splitlines()]
    assert xs and len({r["id"] for r in xs})==len(xs)
    assert all(set(r)=={"id","field","left","right"} and r["field"] in ("actual","forecast") for r in xs)
    xp=np
    if args.device=="cuda":
        import cupy as xp
        if xp.cuda.runtime.getDeviceCount()!=1: p.error("Expose exactly one assigned GPU with CUDA_VISIBLE_DEVICES")
    host=(lambda x:x) if xp is np else xp.asnumpy
    start=time.perf_counter()
    w,v=train(args.seed,xp,4096,16)
    def predict(doc,field):
        feat,vals,spans=candidates(doc,field)
        scores=host(xp.tanh(xp.asarray(feat)@w)@v)
        ix=int(scores.argmax())
        # Refuse tied best evidence, even when both cells have the same displayed number.
        if (np.abs(scores-scores[ix])<1e-6).sum()>1:
            ix=len(vals)-1
        return {"value":vals[ix],"span":spans[ix]}
    validation=list(examples(81203,512))
    correct=sum(predict(d,f)["value"]==g for d,f,g in validation)
    predictions=[{"id":r["id"],"sources":[predict(r[k],r["field"]) for k in ("left","right")]} for r in xs]
    info=dict(device=args.device,seed=args.seed,train_worlds=4096,validation_n=len(validation),
              validation_correct=correct,input_sha256=digest(args.inputs),script_sha256=digest(Path(__file__)),
              method="MLP evidence selector with unknown candidate; no Qwen update",
              array_version=xp.__version__,seconds=round(time.perf_counter()-start,3),
              predictions=predictions)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open("x",encoding="utf8") as out:
        json.dump(info,out,indent=2)
    print(f"{args.device}: validation {correct}/{len(validation)}, {len(xs)} pairs, {info['seconds']}s; {args.out}")


if __name__=="__main__":
    run()
