"""Private, reproducible tables from verified job exports. Missing blocks have null scores.

Usage: python population_tables.py <new-output-folder> <validated-transport> [...]
Never pass older superseded snapshots alongside their final transport.
"""
import argparse, collections, hashlib, json, sys
from pathlib import Path
import numpy as np

here=Path(__file__).resolve().parent; root=here.parent; prev=root/"continuation05"
sys.path.insert(0,str(prev))
from score_snapshot import rd, score, external_score, summarize, transport
from stats import exact_p

FAMS=("qwen3-4b","qwen35-4b","ministral3-3b-instruct")
ORDER=("control","current","obsolete","remove")
def dump(p,obj):
    with p.open("x",encoding="utf-8",newline="\n") as f:json.dump(obj,f,ensure_ascii=False,indent=2,sort_keys=True);f.write("\n")
def ci(groups):
    """Resample clusters, retaining their sizes. Ratio is successes/observations."""
    sizes=np.array([len(x) for x in groups],dtype=int)
    wins=np.array([sum(x) for x in groups],dtype=int)
    rng=np.random.default_rng(4120721); n=len(groups);boot=[]
    for _ in range(25):
        draw=rng.integers(n,size=(400,n));boot.extend(wins[draw].sum(axis=1)/sizes[draw].sum(axis=1))
    return {"correct":int(wins.sum()),"n":int(sizes.sum()),"clusters":n,
            "ci95":np.quantile(boot,[.025,.975]).tolist()}
def paired(a,b):
    assert a.keys()==b.keys() and a
    gains=sum(b[k] and not a[k] for k in a);losses=sum(a[k] and not b[k] for k in a)
    return {"pairs":len(a),"gains":gains,"losses":losses,"p_raw":float(exact_p(gains,losses))}
def adjust(d):
    # Conservative 1 only for the multiplier/rank; an unobserved test has NO p-value.
    ranked=sorted(d,key=lambda n:1 if d[n] is None else d[n]["p_raw"]);q=0
    for j,n in enumerate(ranked):
        if d[n] is not None:
            q=max(q,min(1,(len(d)-j)*d[n]["p_raw"]));d[n]["p_holm"]=q
    return d
def q4_receipt(assets,reader,mode,catalog):
    build=json.loads(assets.get("q4-build.json","{}"))
    identity=catalog[(reader,"q4")]
    if not re_sha(build.get("binary_sha256")) or not re_sha(build.get("sha"),40):
        raise ValueError("Q4 reply missing pinned build receipt")
    # The original server requires an exact nonzero offload log. The later
    # instrumentation ALSO records actual model-buffer/device memory and PID.
    observed=json.loads(assets.get(reader+"-q4-served.json","{}"))
    if observed.get("sha")!=identity["revision"] or observed.get("backend_sha")!=build["sha"] or observed.get("assets")!=identity["assets"]:
        raise ValueError("Q4 runtime/weight identity missing or mismatched")
    import re
    declared=observed.get("args",[]);matches=observed.get("actual_offload",[])
    exact_mode="--reasoning" in declared and declared[declared.index("--reasoning")+1]==mode
    hardware=[]
    for line in assets.get("q4-hardware-observations.ndjson","").splitlines():
        q=json.loads(line)
        if q.get("server")!="qb05-"+reader+"-q4" or mode!="off":continue
        valid=(q.get("weights_sha")==identity["revision"] and q.get("backend_sha")==build["sha"] and q.get("binary_sha")==build["binary_sha256"] and q.get("gpu_delta_mib",0)>=1024 and (q.get("offloaded_layers") or max(q.get("model_buffer_mib",[]),default=0)>=1024))
        if valid:hardware.append({k:q.get(k) for k in ("gpu_delta_mib","model_buffer_mib","offloaded_layers","utc")})
    old_proof=exact_mode and any(re.fullmatch(r"offloaded [1-9]\d*/\d+ layers to GPU",l,re.I) for l in matches)
    if not hardware and not old_proof:raise ValueError("Q4 replies cannot prove named weight residency for this mode")
    return dict(binary_sha256=build["binary_sha256"],model_revision=identity["revision"],positive_layer_log=bool(old_proof),observations=hardware)
def re_sha(x,n=64):return isinstance(x,str) and len(x)==n and all(c in "0123456789abcdef" for c in x)
def run(dest,paths,closed=False):
    if dest.exists():raise ValueError("new snapshot directory required")
    fr=prev/"freeze-B"
    key={x["id"]:x for x in rd(fr/"natural-private-key.json")};vw={x["id"]:x for x in rd(fr/"natural-views.json")}
    ex={x["id"]:x for x in rd(prev/"external-restricted-key.json")};ek={x["id"]:x for x in rd(root/"serving03/exit-restricted-key.json")}
    assert len(key)==532 and len(ex)==600 and len(ek)==48
    group=collections.defaultdict(dict);audit=[]; errors=collections.Counter();identities={};acquisition={}
    catalog={(dict(qwen3=FAMS[0],qwen35=FAMS[1],ministral=FAMS[2])[x["reader"]],x["format"]):x for x in rd(root/"serving03/asset-index.json")}
    for p in paths:
        checked=summarize(p);data,h=transport(p);identities[p.name]=h
        # Only public-facing categories and statuses: do not expose paths or raw diagnostic logs.
        service=json.loads(data["completion-supervisor.json"]) if "completion-supervisor.json" in data else {}
        acquisition[p.name]=dict(stage=service.get("stage",service.get("state")),stages={k:v.get("status") for k,v in service.get("blocks",{}).items()},
                                 q4_binary_sha256=json.loads(data.get("q4-build.json","{}")).get("binary_sha256"))
        for status_file,field in (("parity-evidence-status.json","parity_stage"),("ministral-byte-log-status.json","ministral_parity_stage")):
            if status_file in data:
                st=json.loads(data[status_file]);acquisition[p.name][field]={"stage":st.get("stage"),"utc":st.get("utc"),"blocks":{k:(v if isinstance(v,str) and (v.startswith("returned;") or v.startswith("cut:")) else "startup or operational failure; see private source") for k,v in st.get("blocks",{}).items()}}
        gpu_checks={}
        local_count=0
        for fn,lines in sorted(data.items()):
            if not fn.endswith(".jsonl"):continue
            family=next(f for f in FAMS if fn.startswith(f+"-"))
            idx=(family,("q4" if "-q4-" in fn else "bf16"),("on" if fn.endswith("-on.jsonl") else "off"))
            for row in map(json.loads,lines.splitlines()):
                i,a=row["id"],row["arm"]; u=idx+(a,)
                if "reply" not in row:errors["/".join(idx)]+=1;continue
                if idx[1]=="q4" and idx not in gpu_checks:gpu_checks[idx]=q4_receipt(data,family,idx[2],catalog)
                local_count+=1
                if i in group[u]:raise ValueError("overlapping completed receipts; select disjoint final archives")
                r=row["reply"]
                if i in key:
                    v=key[i]; g=v["gold"];source={x["status"]:x["text"] for x in vw[i]["records"]}
                    score_obj=score(r["raw"],r["stop"],source["current"],source["archived"],g)
                    ok=score_obj["exact"];kind=score_obj["kind"];pop="natural"
                else:
                    pop="exit" if i in ek else ex[i]["dataset"];g=ek[i]["gold"] if i in ek else ex[i]["answer"]
                    kind=external_score(r["raw"],r["stop"],g);ok=kind=="correct"
                group[u][i]=ok
                audit.append(dict(model=family,format=idx[1],thinking=idx[2],arm=a,id=i,population=pop,
                    outcome=kind,raw=r["raw"],stop=r["stop"],logical_sha256=row["logical_sha256"],wire_sha256=row["wire_sha256"],reference=g))
        assert local_count==checked["total_unique_replies"]
        acquisition[p.name]["q4_evidence"]={"/".join(k):v for k,v in gpu_checks.items()}
    natural={};external={};exit_tables={};allviews={};exitvec={};fields={}
    for f in FAMS:
        for typ in ("bf16","q4"):
            for mode in (("off",) if f==FAMS[2] else ("off","on")):
                ix=(f,typ,mode);sn="/".join(ix);natural[sn]={};external[sn]={}
                for a in sorted({v["arm"] for v in rd(fr/"natural-requests.json")}):
                    z=group[ix+(a,)]; obs={k:x for k,x in z.items() if k in key}; t={}
                    views_by_type=None
                    if set(obs)==key.keys():
                        by=collections.defaultdict(dict); meta={}
                        for i,ok in obs.items():
                            v=key[i];by[v["lineage"]][v["view"]]=ok;meta[v["lineage"]]=(v["source"],v["subgroup"])
                        assert len(by)==133 and all(set(x)==set(ORDER) for x in by.values())
                        binary={j:all(x.values()) for j,x in by.items()}
                        allviews[ix+(a,)]=binary;t=ci([[binary[j]] for j in sorted(binary)])
                        views_by_type={name:{"correct":sum(x[name] for x in by.values()),"n":len(by)} for name in ORDER}
                        if a in ("f1p1g1","f1p0g0"):
                            sub=collections.defaultdict(list)
                            for j in sorted(binary):sub[" / ".join(meta[j])].append(binary[j])
                            fields[sn+"/"+a]={k:{"correct":sum(s),"n":len(s)} for k,s in sub.items()}
                    natural[sn][a]={"observed":len(obs),"expected":532,"allviews":t or None,"per_view":views_by_type}
                for ds in ("ConflictBank","FaithEval"):
                    external[sn][ds]={}
                    for a in ("ground0-grammar0","ground0-grammar1","ground1-grammar0","ground1-grammar1"):
                        obs={k:x for k,x in group[ix+(a,)].items() if k in ex and ex[k]["dataset"]==ds}; gs=collections.defaultdict(list)
                        for i in sorted(obs):gs[ex[i]["cluster"]].append(obs[i])
                        subsets={}
                        for s in sorted({v["subset"] for v in ex.values() if v["dataset"]==ds}):
                            keys={i for i,v in ex.items() if v["dataset"]==ds and v["subset"]==s}
                            arrived=keys & obs.keys()
                            subsets[s]={"expected":len(keys),"observed":len(arrived),"correct":sum(obs[i] for i in keys) if keys==arrived else None}
                        external[sn][ds][a]={"observed":len(obs),"expected":300,"exact":ci(list(gs.values())) if len(obs)==300 else None,"subsets":subsets}
                z=group[ix+("host_exit_packet",)];exit_tables[sn]={}
                if set(z)==ek.keys():exitvec[ix]=z
                for sg,n in (("frozen",16),("fresh",32)):
                    o=[x for k,x in z.items() if ek[k]["historical_group"]==sg]
                    exit_tables[sn][sg]={"observed":len(o),"correct":sum(o) if len(o)==n else None,"expected":n}
    def compare(a,b):
        return paired(a,b) if a is not None and b is not None else None
    ref=allviews.get((FAMS[0],"bf16","off","f1p1g1"))
    second1=adjust({f:compare(ref,allviews.get((f,"bf16","off","f1p1g1"))) for f in FAMS[1:]})
    second2=adjust({f:compare(allviews.get((f,"bf16","off","f1p1g1")),allviews.get((f,"q4","off","f1p1g1"))) for f in FAMS})
    host=rd(prev/"host-exit-observations.json"); host_vec={}
    from exit_inputs import extract
    _,historical_key=extract(root/"prep/legacy-exit/cases.json") # verifies the fixed case-bank hash
    assert {x["id"]:x for x in historical_key}==ek
    for r in host["rows"]:
        i=r["id"];assert i not in host_vec and r["expected"]==ek[i]["gold"] and r["group"]==ek[i]["historical_group"]
        assert r["evidence_unchanged_after_answer"] is True
        host_vec[i]=r["observed"]==r["expected"]
    assert host_vec.keys()==ek.keys() and sum(host_vec.values())==host["correct"]
    second3=adjust({f:compare(exitvec.get((f,"bf16","off")),host_vec) for f in FAMS})
    summary={"status":"acquisition closed; incomplete strata explicitly unmeasured" if closed else "observed snapshot; inspect missing blocks before paper sign-off","acquisition_closed":closed,"acquisition":acquisition,"total_unique_replies":len(audit),
             "transports":identities,"error_attempts":dict(errors),"natural":natural,"external":external,"exit":exit_tables,
             "source_field_sensitivity":fields,"natural_full_vs_qwen":second1,"q4_vs_bf16":second2,
             "primary_paired":compare(allviews.get((FAMS[0],"bf16","off","f1p0g0")),ref),
             "host_exit":{"mode":host["mode"],"host_implementation_at_replay_sha256":host["source_sha256"],"groups":{s:{"correct":sum(v for i,v in host_vec.items() if ek[i]["historical_group"]==s),"n":sum(v["historical_group"]==s for v in ek.values())} for s in ("frozen","fresh")},"host_minus_reader":second3},
             "scope":"Frozen structured revision comparison, not evidence of general natural reading or GUI actions."}
    outcomes=collections.defaultdict(collections.Counter)
    for r in audit:
        k="/".join(r[i] for i in ("model","format","thinking","population","arm"));outcomes[k][r["outcome"]]+=1
    summary["terminal_outcome_counts"]={k:dict(v) for k,v in sorted(outcomes.items())}
    assert sum(sum(v.values()) for v in outcomes.values())==summary["total_unique_replies"]
    from revised_analysis import extend
    extend(summary,allviews,key,vw)
    summary["execution_coverage"]={"/".join(idx):{"terminal_replies":sum(1 for r in audit if (r["model"],r["format"],r["thinking"])==idx),"planned":6704}
                                  for idx in (tuple(k.split("/")) for k in natural)}
    if closed:
        last=[v["stages"] for v in acquisition.values() if "qwen35/bf16/off/last" in v["stages"]]
        assert len(last)==1 and last[0]["qwen35/bf16/off/last"]=="failed"
        assert not any(r["model"]==FAMS[1] for r in audit)
        for block,count in summary["execution_coverage"].items():
            fam,fmt,mode=block.split("/");n=count["terminal_replies"]
            count["disposition"]=("not run (serving timeout)" if block==FAMS[1]+"/bf16/off" else
                                 "not run (cut after BF16 serving timeout)" if fam==FAMS[1] else
                                 "complete" if n==count["planned"] else
                                 "partial; score complete arms only" if n else "unmeasured; no terminal reply")
        witness=rd(here/"terminal-witness.json")
        recovered=witness["final_guest_gzip_sha256"] in identities.values()
        replays=[name for name in identities if name.startswith("provider07-")]
        assert not (replays and recovered), "do not mix original Q4 and replay observations"
        summary["evidence_coverage"]={"scope":"Only independently recovered terminal replies are scored.",
            "all_guest_final_bytes_verified":recovered,"job06_final_gzip_sha256":witness["final_guest_gzip_sha256"],
            "job06_provider_end_utc":witness["end"],"guest_line_counts_not_scores":witness["final_guest_ledger_lines_including_operational_errors"],
            "scored_unique_replies":len(audit),"q4_recovery_replay_transports":replays,
            "q4_source":"original archived Q4, not repeated" if recovered else "matched recovery replay, not original Q4 ratings" if replays else "original Q4 payload unavailable; no scores imputed"}
        if not recovered:
            for fam in (FAMS[0],FAMS[2]):
                row=summary["execution_coverage"][fam+"/q4/off"]
                if not row["terminal_replies"]:
                    row["disposition"]="executed in guest; final raw export not independently recovered; unscored"
    dest.mkdir(parents=True,exist_ok=False)
    dump(dest/"stats.json",summary)
    strata=collections.defaultdict(list)
    for x in audit:strata[(x["model"],x["format"],x["thinking"],x["population"])].append(x)
    expected={"natural":4256,"ConflictBank":1200,"FaithEval":1200,"exit":48}
    sample=[];coverage={};supplement=[]
    for s,rows in sorted(strata.items()):
        n=expected[s[-1]]
        if len(rows)>n:raise ValueError("unexpected output population")
        take=(len(rows)+9)//10 if len(rows)==n else 0
        ranked=sorted(rows,key=lambda x:hashlib.sha256(("qbnight-output-audit-412|"+x["id"]+"|"+x["arm"]).encode()).digest())
        sample.extend(ranked[:take]);coverage["/".join(s)]={"observed":len(rows),"expected":n,"sampled":take}
        if closed and len(rows)<n:
            extra=(len(rows)+9)//10
            supplement.extend(ranked[:extra]);coverage["/".join(s)]["partial_supplement_n"]=extra
    dump(dest/"output-audit-private.json",{"sampling":"Frozen SHA256 rank within completed model/backend/mode/population; ceil(10%). No partial stratum certified.",
         "observed_replies":len(audit),"strata":coverage,"sample_n":len(sample),"sample":sample})
    if closed:
        assert len(sample)+len(supplement)>=len(audit)/10
        dump(dest/"closed-output-audit-private.json",{"status":"Acquisition closed; no missing predictions imputed.",
             "sampling":"First preserve the registered sample of complete strata. Supplemental sample applies the same frozen rank to every partial stratum that returned terminal replies, taking ceil(10%) within each. No sample is drawn from no-response strata.",
             "observed_replies":len(audit),"strata":coverage,"registered_n":len(sample),"supplemental_n":len(supplement),"sample_n":len(sample)+len(supplement),
             "registered":sample,"partial_supplement":supplement})
    return summary
if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("new_dir",type=Path);ap.add_argument("transport",type=Path,nargs="+");ap.add_argument("--closed",action="store_true",help="Use only after acquisition is terminal; include partial-stratum audit supplement.");ns=ap.parse_args()
    print(run(ns.new_dir,ns.transport,ns.closed)["total_unique_replies"],"verified replies")
