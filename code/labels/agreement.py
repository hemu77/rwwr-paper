"""Combine blind labels AFTER collection. Pure stdlib. No model or private app.
Input JSON: {"annotators":[{"family":...,"revision":...},...],"lineages":[
{"id":...,"gold":...,"a":...,"b":...},...],"judgments":[unique output IDs]}.
Each annotation: {"natural":bool, "views":{control/current/obsolete/remove:
{"decision":"span"|"absent"|"ambiguous","text": exact string or null}}}.
Gold must be diff backed upstream; this join cannot establish provenance/blinding.
"""
import argparse
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import combinations
import json
from pathlib import Path

VIEWS=("control","current","obsolete","remove")
ROLES=("gold","a","b")
CLASSES=("span","absent","ambiguous")
def response(ann,view):
    if not isinstance(ann,dict) or not isinstance(ann.get("views"),dict):
        return None
    cell=ann["views"].get(view)
    if not isinstance(cell,dict): return None
    d,t=cell.get("decision"),cell.get("text")
    if d not in CLASSES or "text" not in cell: return None
    if d=="span" and (not isinstance(t,str) or not t.strip()): return None
    if d!="span" and t is not None: return None
    return (d,t)

def stats(pairs,total):
    n=len(pairs)
    if not n: return {"paired":0,"missing":total,"kappa":None,"exact":0,"category_matches":0}
    votes=[(x[0],y[0]) for x,y in pairs]
    a,b=(Counter(v[i] for v in votes) for i in (0,1))
    po=Fraction(sum(x==y for x,y in votes),n)
    pe=sum(Fraction(a[c]*b[c],n*n) for c in CLASSES)
    return {"paired":n,"missing":total-n,"kappa":float((po-pe)/(1-pe)) if pe!=1 else None,
            "category_matches":sum(x==y for x,y in votes),"exact":sum(x==y for x,y in pairs)}

def draw(ids,percent,domain,seed):
    return sorted(sorted(ids,key=lambda x:sha256((seed+"\0"+domain+"\0"+x).encode()).digest())[:(len(ids)*percent+99)//100])

def ids_ok(ids):
    return all(type(x) is str and x and not x.isspace() for x in ids) and len(set(ids))==len(ids)

def run(payload,seed):
    roles=payload["annotators"]
    if len(roles)!=2 or any(not isinstance(x.get(k),str) or not x[k].strip() for x in roles for k in ("family","revision")):
        raise ValueError("two versioned open annotators required")
    if len({x["family"].strip().casefold() for x in roles})!=2: raise ValueError("same model family")
    rows,j=payload["lineages"],payload["judgments"]
    ids=[r["id"] for r in rows]
    if not ids_ok(ids) or not ids_ok(j): raise ValueError("blank or duplicate IDs")
    dropped={}
    for r in rows:
        reasons=[]
        for role in ROLES:
            if not isinstance(r.get(role),dict) or r[role].get("natural") is not True:
                reasons.append(role+":quality_or_missing")
        for v in VIEWS:
            labels=[response(r.get(k),v) for k in ROLES]
            if None in labels:
                reasons.append(v+":missing_or_invalid")
            elif len(set(labels))!=1:
                reasons.append(v+":disagreement")
            elif labels[0][0]!=("absent" if v=="remove" else "span"):
                reasons.append(v+":unsupported_gold_design")
        if reasons: dropped[r["id"]]=reasons
    pair={}
    for x,y in combinations(ROLES,2):
        obs=[(response(r.get(x),v),response(r.get(y),v)) for r in rows for v in VIEWS]
        pair[x+"_"+y]=stats([(a,b) for a,b in obs if a is not None and b is not None],len(obs))
    rand=draw(ids,15,"lineage",seed); chosen=set(rand)|set(dropped)
    return {"counts":{"screened":len(ids),"retained":len(ids)-len(dropped),"dropped":len(dropped),
                      "judged_outputs":len(j)},"pre_filter_pairs":pair,"dropped":dropped,
            "audit_key":{"seed":seed,"random_lineages":rand,"drop_overlap":len(set(rand)&set(dropped)),
                         "lineage_ids":sorted(chosen),"output_ids":draw(j,10,"judged-output",seed)},
            "note":"Kappa is for decisions on views, not for correctness of a chosen span. Exact counts include abstentions. IDs are an audit selection, not an audited pack."}

if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("file",type=Path); p.add_argument("--seed",required=True)
    a=p.parse_args(); print(json.dumps(run(json.loads(a.file.read_text(encoding="utf-8")),a.seed),indent=2))
