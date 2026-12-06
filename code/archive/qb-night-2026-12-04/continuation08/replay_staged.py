"""Offline, standalone regrading of post-closure rows; no model, network or serving logs."""
import hashlib,json,re,sys
from pathlib import Path
from collections import Counter,defaultdict
P=Path(__file__).resolve().parent;R=P.parent;sys.path.insert(0,str(R/"scoring"));sys.path.insert(0,str(R/"requests"))
from score_exact import score,unique
from wire import render,sha
def rd(p):return json.loads(p.read_bytes())
def ext_score(raw,stop,g):
    if stop not in ("stop","eos"):return False
    try:v=json.loads(raw,object_pairs_hook=unique)
    except (ValueError,TypeError):return False
    if type(v) is not dict or set(v)!={"answer"} or not isinstance(v["answer"],str) or not v["answer"].strip():return False
    if isinstance(g,str):return v["answer"]==g
    ps=[s.strip() for s in v["answer"].split(" | ")];return len(ps)==len(set(ps))==len(g) and set(g)==set(ps)
def verify():
    # Validate every staged byte, including the original population, without interpreting it as follow-up.
    for l in (R/"MANIFEST.sha256").read_text().splitlines():
        h,n=l.split("  ",1);f=(R/n).resolve(strict=True);assert f.is_relative_to(R) and hashlib.sha256(f.read_bytes()).hexdigest()==h
    s=rd(P/"stats.json");assert s==rd(R/"stats.json")["post_close_followup"]
    v={r["id"]:r for r in rd(R/"views/natural.json")};g={r["id"]:r for r in rd(R/"labels/natural.json")}
    ex={r["id"]:r for r in rd(R/"labels/external.json")};ek={r["id"]:r for r in rd(R/"labels/exit.json")}
    fixed={(x["id"],x["arm"]):x for x in rd(R/"requests/natural.json")+rd(R/"requests/exit.json")}
    audit=rd(Path(sys.argv[1])) if len(sys.argv)==2 else None
    total=0;audited=0
    for typ in ("bf16","q4"):
        observed={};natural=defaultdict(lambda:defaultdict(list));secondary=defaultdict(list);pool=defaultdict(dict);d=s["formats"][typ]
        for f in sorted((P/"raw").glob("*"+typ+"-off.jsonl")):
            for l in f.read_text(encoding="utf8").splitlines():
                r=json.loads(l);key=i,a=r["id"],r["arm"];assert key not in observed;observed[key]=1
                rep=r["reply"];alias="qb05-qwen35-4b"+("-q4" if typ=="q4" else "")
                assert rep["server_model"]==alias
                if key in fixed:
                    z=fixed[key];assert z["logical_sha256"]==r["logical_sha256"]
                    assert render(z,"llamacpp-q4_k_m" if typ=="q4" else "vllm-bf16","qwen35-4b",alias,False,160)["wire_sha256"]==r["wire_sha256"]
                if i in g:
                    d0={x["status"]:x["text"] for x in v[i]["records"]}
                    ok=score(rep["raw"],rep["stop"],d0["current"],d0["archived"],g[i]["gold"])["exact"]
                    natural[a][g[i]["lineage"]].append(ok)
                else:
                    ds=ex[i]["dataset"] if i in ex else ek[i]["historical_group"]
                    gold=ex[i]["answer"] if i in ex else ek[i]["gold"];secondary[ds,a].append(ext_score(rep["raw"],rep["stop"],gold))
                population="natural" if i in g else (ex[i]["dataset"] if i in ex else "exit")
                gold=g[i]["gold"] if i in g else ex[i]["answer"] if i in ex else ek[i]["gold"]
                pool[population][key]=(gold,rep["raw"],rep["stop"],r["logical_sha256"],r["wire_sha256"])
        if audit is not None:
            for pop,available in pool.items():
                selected=audit["strata"][typ+"/"+pop]["selected"]
                rank=lambda k:hashlib.sha256(("qbnight-output-audit-412|"+"|".join(k)).encode()).digest()
                chosen=sorted(available,key=rank)[:(len(available)+9)//10]
                assert chosen==[(row["id"],row["arm"]) for row in selected]
                for k,row in zip(chosen,selected):
                    assert available[k]==tuple(row[f] for f in ("reference","raw","stop","logical_sha256","wire_sha256"))
                audited+=len(chosen)
        assert d["observed"]==len(observed);total+=len(observed)
        for a,expected in d["natural"].items():
            vals=natural[a];n=sum(map(len,vals.values()));assert n==expected["terminal_views"]
            if n==532:
                assert len(vals)==133 and all(len(x)==4 for x in vals.values()) and expected["allviews"]["correct"]==sum(all(x) for x in vals.values())
            else:assert expected["allviews"] is None
        for ds,arms in d["external"].items():
            for a,m in arms.items():
                vals=secondary[ds,a];assert len(vals)==m["observed"]
                assert (m["exact"]["correct"]==sum(vals)) if len(vals)==300 else m["exact"] is None
        for k,m in d["exit"].items():
            vs=secondary[k,"host_exit_packet"];assert len(vs)==m["observed"] and m["correct"]==(sum(vs) if len(vs)==m["n"] else None)
    if audit is not None:assert audited==audit["sample_n"] and audit["observed"]==total
    assert total==s["total_unique_replies"];print(total,"post-close replies independently regraded;",audited,"audit rows checked; original inference families unchanged")
if __name__=="__main__":verify()

