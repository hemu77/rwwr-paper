"""Score sealed report pairs. A malformed answer or unsupported number is never an abstention."""
import argparse
import hashlib
import json
from pathlib import Path
import re

COMMIT={"transfer":"322df3b4916c8869354c87515b182b9c8c784af1aeab5e36be37978ce255f16a",
        "lockbox":"4830b1a6c35f44554109ddc231fef77c97fabce8847e14a33938a3bd64a0c383"}
ROOT=Path(__file__).resolve().parent


def lines(p):
    return list(map(json.loads,p.read_text(encoding="utf8").splitlines()))


def corpus(split):
    inputs=lines(ROOT/f"{split}.inputs.jsonl")
    labels=lines(ROOT/f"{split}.gold.jsonl")
    assert all(a["id"]==b["id"] for a,b in zip(inputs,labels,strict=True))
    combined=[a|b for a,b in zip(inputs,labels,strict=True)]
    assert hashlib.sha256(json.dumps(combined,sort_keys=True,separators=(",",":")).encode()).hexdigest()==COMMIT[split]
    assert len({r["id"] for r in labels})==len(labels)
    return {r["id"]:r["gold"] for r in labels}


def score(gold,pred):
    assert len(pred)==len(gold) and {r[0] for r in pred}==gold.keys()
    out=dict(pairs=0,exact_pairs=0,slots=0,answerable=0,correct_numeric=0,wrong_numeric=0,
             false_numeric_on_unknown=0,correct_abstain=0,unnecessary_abstain=0,invalid=0)
    for ident,values in pred:
        assert len(values)==2
        out["pairs"]+=1
        out["exact_pairs"]+=values==gold[ident]
        for v,g in zip(values,gold[ident],strict=True):
            out["slots"]+=1
            out["answerable"]+=g!="unknown"
            if v is None:
                out["invalid"]+=1
            elif v=="unknown":
                out["correct_abstain" if g=="unknown" else "unnecessary_abstain"]+=1
            else:
                assert v.isascii() and v.isdigit(),(ident,v)
                out["correct_numeric" if v==g else "wrong_numeric"]+=1
                out["false_numeric_on_unknown"]+=g=="unknown"
    return out


def lead_values(row):
    """Post-hoc format sensitivity check, gold-blind. Grades the lead, not trailing prose."""
    if row["finish"]!="stop": return [None,None]
    first=[line.strip() for line in row["answer"].splitlines() if line.strip()][:2]
    if len(first)!=2: return [None,None]
    ms=[re.fullmatch(r"(?:(?:\[S([12])\]|S([12]))\s*[:=-]?\s*(?:value\s*[:=]\s*)?)?"
                     r"(unknown|\d{1,3}(?:,\d{3})+|\d+)[.;]?",s,re.I) for s in first]
    if not all(ms): return row["values"]
    tags=[m[1] or m[2] for m in ms]
    vals=[m[3].lower().replace(",","") for m in ms]
    if tags in ([None,None],["1","2"]): return vals
    if tags==["2","1"]: return vals[::-1]
    return [None,None]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--split",choices=COMMIT,required=True)
    p.add_argument("--ranker",type=Path,nargs="+",required=True)
    p.add_argument("--stock",type=Path,required=True)
    p.add_argument("--gateway",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    gold=corpus(a.split)
    sha=hashlib.sha256((ROOT/f"{a.split}.inputs.jsonl").read_bytes()).hexdigest()
    summary={}
    for f in a.ranker:
        j=json.loads(f.read_text(encoding="utf8"))
        assert j["input_sha256"]==sha
        key=f"ranker-{j['device']}-{j['seed']}"
        assert key not in summary
        summary[key]=score(gold,[(r["id"],[s["value"] for s in r["sources"]]) for r in j["predictions"]])
    stock=lines(a.stock)
    assert all(r["input_sha256"]==sha for r in stock)
    for arm in ("prose","lookup"):
        summary["stock-"+arm]=score(gold,[(r["id"],r["values"]) for r in stock if r["arm"]==arm])
        summary["stock-"+arm+"-lead"]=score(gold,[(r["id"],lead_values(r)) for r in stock if r["arm"]==arm])
    summary["gateway"]=score(gold,[(r["id"],r["values"]) for r in lines(a.gateway) if r["stage"]=="transfer"])
    with a.out.open("x",encoding="utf8") as f: json.dump(summary,f,indent=2)
    for k,v in summary.items(): print(k,v)


if __name__=="__main__": main()
