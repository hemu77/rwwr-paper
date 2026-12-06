"""Retrospective two-option decision probe; no generation, no weight edit and no model download."""
import csv
import json
import sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parent
OLD=ROOT.parent/"actual_forecast_probe"
sys.path.insert(0,str(OLD))
from layouts import PAIRS

def main():
    p=OLD/"layouts-ljp3cchu"
    cases=json.loads((p/"cases.json").read_text()); ids=sorted(cases)
    stock={r["case"]:r["stock_correct"]=="True" for r in csv.DictReader((p/"answers.csv").read_text().splitlines())}
    y=[]; fam=[]; pair=[]
    for k in ids:
        v=cases[k]; options=list(map(str,PAIRS[v["pair"]]))
        assert all(v["report"].count(n)==1 for n in options)
        options.sort(key=v["report"].index)
        y.append((-1,1)[options.index(v["expected"])]);fam.append(v["layout"]);pair.append(v["pair"])
    y,fam,pair=map(np.array,(y,fam,pair)); z={}
    for fn in ("2-on-last.npz","3-on-first.npz"):
        with np.load(p/fn) as a:
            for k in a.files:
                if k in z: assert np.array_equal(z[k],a[k])
                z[k]=a[k]
    out={}
    for layer in (13,24,34):
        X=np.stack([z[f"{k}_L{layer}"] for k in ids]).astype("float64")
        X/=np.linalg.norm(X,axis=1)[:,None]; preds={}; null={}
        for f in sorted(set(fam)):
            for v in sorted(set(pair)):
                tr=(fam!=f)&(pair!=v);te=(fam==f)&(pair==v)
                assert tr.sum()==60 and te.sum()==4 and y[tr].sum()==0 and y[te].sum()==0
                u=X[tr].mean(0);a=X[tr]-u;b=X[te]-u
                mat=b@a.T@np.linalg.solve(a@a.T+0.05*np.eye(len(a)),np.column_stack([y[tr],np.random.default_rng(1701).permutation(y[tr])]))
                for j,i in enumerate(np.flatnonzero(te)):
                    assert ids[i] not in preds
                    preds[ids[i]]=bool((1 if mat[j,0]>=0 else -1)==y[i])
                    null[ids[i]]=bool((1 if mat[j,1]>=0 else -1)==y[i])
        assert len(preds)==96
        out[layer]=dict(exact=sum(preds.values()),shuffle=sum(null.values()),by_layout={f:sum(preds[k] for k in ids if cases[k]['layout']==f) for f in sorted(set(fam))},decisions=preds)
    with (ROOT/"typed-readout.json").open("x") as fp:json.dump(dict(stock=sum(stock[k] for k in ids),n=96,heads=out),fp,indent=2)
    print([(l,v['exact'],v['shuffle'],v['by_layout']) for l,v in out.items()])
if __name__=="__main__":main()
