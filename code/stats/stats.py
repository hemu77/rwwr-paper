"""Natural-lineage primary test ONLY. Pure stdlib, no product dependency.
Input JSON keys: frozen_base_ids (array), dispatches (array).
One row per ID x arm x view, boolean exact scored OR missing, never a retry as n.
Missing or duplicate dispatches block the primary table. This utility does not
certify the accept-list, experiment manifest, raw scorer, or other hypotheses.
"""
import argparse
from collections import Counter
from fractions import Fraction
from itertools import product
import json
from math import comb
from pathlib import Path
import random

VIEWS=("control","current","obsolete","remove")
ARMS=("filter_only","full")
def partnered(rows,base_ids):
    if not base_ids or any(type(i) is not str or not i.strip() for i in base_ids) or len(set(base_ids))!=len(base_ids):
        raise ValueError("need unique frozen IDs")
    required=set(product(base_ids,ARMS,VIEWS)); cells={}
    for r in rows:
        key=(r["lineage_id"],r["arm"],r["view"])
        if key not in required or key in cells: raise ValueError("wrong or duplicate dispatch")
        if type(r.get("exact")) is not bool: raise ValueError("missing or nonboolean score")
        cells[key]=r["exact"]
    if cells.keys()!=required: raise ValueError("incomplete primary block")
    return [(all(cells[i,"filter_only",v] for v in VIEWS),all(cells[i,"full",v] for v in VIEWS)) for i in sorted(base_ids)]

def exact_p(gains,losses):
    n=gains+losses
    return min(Fraction(1),Fraction(2*sum(comb(n,k) for k in range(min(gains,losses)+1)),2**n))

def report(pairs,seed=4120721,replicates=10000):
    if not pairs or replicates<1000: raise ValueError("empty or too few resamples")
    n=len(pairs); effects=[int(b)-int(a) for a,b in pairs]
    c=Counter(effects); rng=random.Random(seed)
    boot=sorted(sum(rng.choices(effects,k=n))/n for _ in range(replicates))
    def percentile(p):
        at=(len(boot)-1)*p; lo=int(at); return boot[lo]+(at-lo)*(boot[min(lo+1,len(boot)-1)]-boot[lo])
    return {"n_lineages":n,"filter_only_all_views":sum(a for a,b in pairs),"full_all_views":sum(b for a,b in pairs),
            "gain":c[1],"loss":c[-1],"unchanged":c[0],"paired_difference":sum(effects)/n,
            "two_sided_p":float(exact_p(c[1],c[-1])),"cluster_percentile_95":[percentile(.025),percentile(.975)],
            "bootstrap_seed":seed,"bootstrap_replicates":replicates,"unit":"lineage"}

if __name__=="__main__":
    ap=argparse.ArgumentParser(); ap.add_argument("input",type=Path); a=ap.parse_args()
    d=json.loads(a.input.read_text(encoding="utf-8")); print(json.dumps(report(partnered(d["dispatches"],d["frozen_base_ids"])),indent=2))
