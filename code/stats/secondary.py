"""Paper-table utilities only: no imputation, family shrinkage, row resampling, model calls or paper edits."""
from collections import defaultdict
from fractions import Fraction
import math
import random

def holm(pvalues, frozen_family):
    keys=tuple(frozen_family)
    if not keys or len(set(keys))!=len(keys) or set(pvalues)!=set(keys):
        raise ValueError("missing, extra or repeated hypothesis")
    if any(type(x) not in (int,float,Fraction) or not math.isfinite(x) or not 0<=x<=1 for x in pvalues.values()):
        raise ValueError("invalid p-value; do not treat a cut arm as zero")
    last=0;adj={}
    for i,k in enumerate(sorted(keys,key=lambda h:(pvalues[h],h))):
        last=min(1,max(last,(len(keys)-i)*pvalues[k]))
        adj[k]=last
    return adj

def cluster_interval(observations,frozen_units,seed=4120721,b=10000):
    """Each tuple = (lineage, source_cluster, bounded outcome). Equal lineage point; resample entire clusters."""
    if len(set(frozen_units))!=len(frozen_units) or not frozen_units or b<1000:raise ValueError("invalid freeze/bootstrap")
    ids=set();groups=defaultdict(list)
    for i,cluster,value in observations:
        if i in ids or not isinstance(cluster,str) or not cluster.strip() or type(value) not in (int,float,bool) or not -1<=value<=1:raise ValueError("ambiguous or invalid observation")
        ids.add(i);groups[cluster].append(float(value))
    if ids!=set(frozen_units):raise ValueError("cannot compare partial populations")
    summaries=[(sum(groups[g]),len(groups[g])) for g in sorted(groups)]
    point=sum(x for x,n in summaries)/len(ids)
    if len(summaries)==1:return dict(estimate=point,ci95=None,clusters=1,lineages=len(ids))
    rng=random.Random(seed);samples=[]
    for _ in range(b):
        units=rng.choices(summaries,k=len(summaries))
        samples.append(sum(v for v,n in units)/sum(n for v,n in units))
    samples.sort()
    def percentile(q):
        x=q*(len(samples)-1);i=int(x)
        return samples[i]+(samples[min(i+1,len(samples)-1)]-samples[i])*(x-i)
    return dict(estimate=point,ci95=[percentile(.025),percentile(.975)],clusters=len(summaries),lineages=len(ids),seed=seed,b=b)

def allviews(exact_by_view):
    if set(exact_by_view)!={"control","current","obsolete","remove"} or any(type(x)!=bool for x in exact_by_view.values()):
        raise ValueError("all four observed binary scores required, including abstention")
    return all(exact_by_view.values())
