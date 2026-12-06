"""Synthetic field-binding fixtures. The binder receives the report text and the request, never the rubric."""
import hashlib
import json
import random
import re
from pathlib import Path

PRIOR = Path(__file__).resolve().parent / "layouts-ljp3cchu"
FIELDS = ("actual","forecast")
ARMS = ("raw","column","cell")

def fixtures():
    files=(PRIOR/"cases.json").read_bytes()
    prior=json.loads((PRIOR/"metrics.json").read_text())
    assert hashlib.sha256(files).hexdigest()==prior["manifest_sha256"]
    before=json.loads(files); out={}
    for err in prior["mistakes"]:
        k=err["id"]; p=before[k]
        out[k]=dict(p,group="replay",region="North",month="June",old_wrong=err["raw"])
    assert len(out)==8
    rng=random.Random(411092)
    values=iter(rng.sample([x for x in range(201,997) if str(x) not in {v["expected"] for v in out.values()}],160))
    for layout in ("monthly_csv","footer_tsv","metric_rows","two_months"):
        for i in range(4):
            codes=("K","M") if i%2==0 else ("M","K")
            a,b=codes
            ordered=("M","K") if i<2 else ("K","M")
            actual,forecast=next(values),next(values)
            nums={a:actual,b:forecast}
            vals=[str(nums[c]) for c in ordered]
            key=f"Key: {a}=actual; {b}=forecast."
            region,other=("West","East") if i%2==0 else ("East","West")
            month,other_m=("May","July") if i<2 else ("July","May")
            def rowfirst(target,decoy): return [target,decoy] if i in (1,2) else [decoy,target]
            if layout=="metric_rows":
                regions=([region,other] if i<2 else [other,region])
                rows=["field | "+" | ".join(regions)]
                for code in ordered:
                    rows.append(" | ".join([code]+[str(nums[code] if r==region else next(values)) for r in regions]))
                s="\n".join([month+" closed tickets.",*rows,key])
            elif layout=="two_months":
                header="region|"+"|".join(ordered); target="|".join([region,*vals])
                # The same codes mean the opposite in the other month.
                otherkey=f"Key: {b}=actual; {a}=forecast."
                good="\n".join([f"[{month}]",key,header,target])
                bad="\n".join([f"[{other_m}]",otherkey,header,f"{region}|{next(values)}|{next(values)}"])
                s="Closed tickets\n"+"\n".join(rowfirst(good,bad))
            else:
                sep="," if layout=="monthly_csv" else "\t"
                dims=["month","region"] if layout=="monthly_csv" else ["region","month"]
                def line(m,r,vs):
                    keys=dict(region=r,month=m)
                    return sep.join([*(keys[d] for d in dims),*vs])
                target=line(month,region,vals)
                wrong=line(other_m,region,[str(next(values)),str(next(values))])
                otherrow=line(month,other,[str(next(values)),str(next(values))])
                lines=[sep.join(dims+list(ordered)),*rowfirst(target,wrong),otherrow]
                s="\n".join(["Closed tickets",*([key,*lines] if layout=="monthly_csv" else [*lines,key])])
            for field,answer in zip(FIELDS,(actual,forecast)):
                q=f"What is the {field} closed-ticket count for {region} in {month}?"
                raw=("<|im_start|>system\nAnswer the user's question using only the report. Reply with a single integer."
                     "<|im_end|>\n<|im_start|>user\n"+s+"\n"+q+"<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n")
                out[f"{layout}-{i}-{field}"]=dict(group="fresh",layout=layout,field=field,region=region,month=month,
                                                     report=s,prompt=raw,expected=str(answer))
    return out

def one(items):
    if len(items)!=1: raise ValueError("absent or ambiguous binding")
    return items[0]

def bind(report,field,region,month,with_value):
    if field not in FIELDS: raise ValueError("unknown field")
    sections=list(re.finditer(r"(?m)^\[([A-Za-z]+)\]$",report))
    if sections:
        i=one([i for i,m in enumerate(sections) if m[1]==month])
        report=report[sections[i].end():sections[i+1].start() if i+1<len(sections) else None]
    aliases=re.findall(r"\b([A-Z])\s*=\s*(actual|forecast)\b",report)
    code=one([a for a,f in aliases if f==field])
    if len(aliases)!=2 or len(set(a for a,_ in aliases))!=2 or set(f for _,f in aliases)!=set(FIELDS):
        raise ValueError("ambiguous legend")
    lines=[line for line in report.splitlines() if any(d in line for d in ("|",",","\t"))]
    sep=one([d for d in ("|",",","\t") if lines and d in lines[0]])
    head,*rows=[[v.strip() for v in line.split(sep)] for line in lines]
    if len(set(head))!=len(head) or not all(len(r)==len(head) for r in rows): raise ValueError("ambiguous table")
    if not sections and "month" not in head and not re.match(re.escape(month)+r"\b",report):
        raise ValueError("month not confirmed")
    if head[0]=="field":
        j=head.index(region); row=one([r for r in rows if r[0]==code])
        note=f"{field} = row {code}; read column {region}."
    else:
        j=head.index(code); col=head.index("region")
        row=one([r for r in rows if r[col]==region and ("month" not in head or r[head.index("month")]==month)])
        note=f"{field}: column {j+1} ({code}); row {region}, {month}."
    if with_value:
        if not re.fullmatch(r"[0-9]+",row[j]): raise ValueError("not an integer")
        note+=f" Cell: {row[j]}."
    return note

def render(case,arm):
    if arm=="raw": return case["prompt"]
    if arm not in ARMS: raise ValueError(arm)
    note=bind(case["report"],case["field"],case["region"],case["month"],arm=="cell")
    before,after=case["prompt"].split("\nWhat is the ")
    return before+"\nBinding: "+note+"\nWhat is the "+after
