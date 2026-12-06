"""Enroll a disjoint, explicitly post-closure study; do not change any original score."""
from collections import Counter,defaultdict
import argparse,base64,gzip,hashlib,json,re,sys
from pathlib import Path
P=Path(__file__).resolve().parent;R=P.parent;C=R/"continuation06";A=R/"continuation05"
sys.path.insert(0,str(C))
from population_tables import ci,dump,q4_receipt,summarize,transport,rd,score,external_score,ORDER
H=lambda b:hashlib.sha256(b).hexdigest()
Q="qwen35-4b"
pat=re.compile(r"qwen35-4b-(?:natural-)?(?:bf16|q4)-off\.jsonl|qwen35-4b-q4-served\.json|q4-build\.json|q4-hardware-observations\.ndjson|followup-stage\.json|bf-hardware\.json|smoke-(?:bf16|q4)\.json|token-lengths\.json|resource-summary\.json")
def recover(f,expected):
    assert f.resolve(strict=True).parent==(Path.home()/"Downloads").resolve(strict=True) and not f.is_symlink()
    assert re.fullmatch(r"QB08_followup_transport(?: \(\d+\))?\.txt",f.name) and re.fullmatch("[a-f0-9]{64}",expected)
    b=f.read_bytes();head,enc=b.splitlines();z=base64.b64decode(enc,validate=True)
    assert head.decode()==expected==H(z);data=json.loads(gzip.decompress(z))
    assert all(pat.fullmatch(n) for n in data) and json.loads(data["followup-stage.json"])["stage"].startswith("closed:")
    out=P/"provider08-followup.transport"
    if not out.exists():
        with out.open("xb") as dest:dest.write(b)
    assert out.read_bytes()==b
    print("Follow-up terminal transport SHA-256",expected)
def go(out,file,original_dir):
    assert not out.exists();original=rd(original_dir/"stats.json")
    assert original["acquisition_closed"] and original["execution_coverage"][Q+"/bf16/off"]["terminal_replies"]==0
    for k,t in original["natural"].items():
        if k.startswith(Q+"/"):assert all(a["allviews"] is None for a in t.values())
    checked=summarize(file);raw,sha=transport(file);assert all(pat.fullmatch(n) for n in raw)
    status=json.loads(raw["followup-stage.json"]);assert status["stage"].startswith("closed:")
    protocol=H((P/"FOLLOWUP.md").read_bytes());fr=A/"freeze-B"
    labels={r["id"]:r for r in rd(fr/"natural-private-key.json")};vws={r["id"]:r for r in rd(fr/"natural-views.json")}
    ex={r["id"]:r for r in rd(A/"external-restricted-key.json")};ek={r["id"]:r for r in rd(R/"serving03/exit-restricted-key.json")}
    assert len(labels)==532 and len(ex)==600 and len(ek)==48
    catalog={(Q,r["format"]):r for r in rd(R/"serving03/asset-index.json") if r["reader"]=="qwen35"}
    ar=sorted({r["arm"] for r in rd(fr/"natural-requests.json")});assert len(ar)==8
    ea=["ground0-grammar0","ground0-grammar1","ground1-grammar0","ground1-grammar1"]
    def grade(i,rep):
        if i in labels:
            g=labels[i];ss={s["status"]:s["text"] for s in vws[i]["records"]}
            graded=score(rep["raw"],rep["stop"],ss["current"],ss["archived"],g["gold"]);return "natural",g["gold"],graded["kind"],graded["exact"]
        ref=ex[i]["answer"] if i in ex else ek[i]["gold"];pop=ex[i]["dataset"] if i in ex else "exit"
        kind=external_score(rep["raw"],rep["stop"],ref);return pop,ref,kind,kind=="correct"
    def lineages(per_view):
        if set(per_view)!=labels.keys():return None
        by=defaultdict(dict)
        for k,yes in per_view.items():
            d=labels[k];by[d["lineage"]][d["view"]]=yes
        assert len(by)==133 and all(set(v)==set(ORDER) for v in by.values());return {i:all(v.values()) for i,v in by.items()}
    def pairs(old,new):
        if old is None or new is None:return None
        assert old.keys()==new.keys()
        return dict(n=len(old),gains=sum(new[k] and not old[k] for k in new),losses=sum(old[k] and not new[k] for k in new),both_correct=sum(new[k] and old[k] for k in new),both_wrong=sum(not new[k] and not old[k] for k in new))
    baseline={}
    for file_name,h in original["transports"].items():
        data,digest=transport(C/file_name);assert h==digest
        for fmt in ("bf16","q4"):
            fname="qwen3-4b-natural-"+fmt+"-off.jsonl"
            if fname not in data:continue
            assert fmt not in baseline
            z={v["id"]:grade(v["id"],v["reply"])[-1] for v in map(json.loads,data[fname].splitlines()) if v["arm"]=="f1p1g1" and "reply" in v}
            baseline[fmt]=lineages(z)
            assert sum(baseline[fmt].values())==original["natural"]["qwen3-4b/"+fmt+"/off"]["f1p1g1"]["allviews"]["correct"]
    results={};audits={};nt=0
    for fmt in ("bf16","q4"):
        vals=defaultdict(dict);aud=defaultdict(dict);errs=Counter();stops=Counter();nogold={}
        for fn in (f"{Q}-natural-{fmt}-off.jsonl",f"{Q}-{fmt}-off.jsonl"):
            for s in raw.get(fn,"").splitlines():
                v=json.loads(s);i,arm=v["id"],v["arm"]
                if "reply" not in v:errs[v.get("error","transport")]+=1;continue
                rep=v["reply"];pop,gold,kind,ok=grade(i,rep);key=(i,arm)
                assert key not in nogold;nogold[key]=True;vals[pop,arm][i]=ok;stops[kind]+=1
                aud[pop][key]=dict(id=i,arm=arm,model=Q,format=fmt,thinking="off",population=pop,outcome=kind,reference=gold,raw=rep["raw"],stop=rep["stop"],logical_sha256=v["logical_sha256"],wire_sha256=v["wire_sha256"])
        n=len(nogold);nt+=n;hw=None
        if n:
            proofs=json.loads(raw["smoke-"+fmt+".json"]);assert [x["grammar"] for x in proofs]==[False,True]
            assert all(s["alias"]=="qb05-qwen35-4b"+("-q4" if fmt=="q4" else "") for s in proofs)
            if fmt=="q4":hw=q4_receipt(raw,Q,"off",catalog)
            else:
                h=json.loads(raw["bf-hardware.json"]);lens=json.loads(raw["token-lengths.json"]);meta=json.loads(raw["resource-summary.json"])
                assert h["alias"]=="qb05-qwen35-4b" and h["logged_weight_gib"]>5 and h["at_ready_mib"]-h["baseline_mib"]>5500
                assert lens["max_prompt_tokens"]+160<=4096 and "0.25.1" in meta["cuda_bf16_preflight"]
                assert lens["model_revision"]==catalog[Q,fmt]["revision"] and lens["checked_weight_shards"]=={k:v["hash"] for k,v in catalog[Q,fmt]["assets"].items() if v["purpose"]=="weight"}
                hw=dict(revision=catalog[Q,fmt]["revision"],logged_weight_gib=h["logged_weight_gib"],gpu_memory_delta_mib=h["at_ready_mib"]-h["baseline_mib"],token_window=lens,optimization="O0")
        nat={};ext={};exit_rows={}
        for a in ar:
            group=vals["natural",a];lv=lineages(group)
            nat[a]=dict(terminal_views=len(group),allviews=None if lv is None else ci([[lv[k]] for k in sorted(lv)]))
        for ds in ("ConflictBank","FaithEval"):
            ext[ds]={}
            for a in ea:
                group=vals[ds,a];keys={k for k,r in ex.items() if r["dataset"]==ds};assert len(keys)==300
                if set(group)==keys:
                    clusters=defaultdict(list)
                    for k in sorted(group):clusters[ex[k]["cluster"]].append(group[k])
                    metric=ci(list(clusters.values()))
                else:metric=None
                ext[ds][a]=dict(observed=len(group),exact=metric)
        for group in ("frozen","fresh"):
            keys={k for k,r in ek.items() if r["historical_group"]==group}
            got={k:y for k,y in vals["exit","host_exit_packet"].items() if k in keys}
            exit_rows[group]=dict(observed=len(got),n=len(keys),correct=sum(got.values()) if keys==got.keys() else None)
        full=lineages(vals["natural","f1p1g1"])
        results[fmt]=dict(original_disposition="not run (serving timeout)" if fmt=="bf16" else "cut in original acquisition",expected=6704,observed=n,status=status["blocks"].get(fmt,{}).get("status","not started"),errors=dict(errs),score_categories=dict(stops),hardware=hw,natural=nat,external=ext,exit=exit_rows,matched_full_vs_stock_same_format=pairs(baseline[fmt],full))
        for pop,rows in aud.items():
            limit=dict(natural=4256,ConflictBank=1200,FaithEval=1200,exit=48)[pop];rank=lambda k:hashlib.sha256(("qbnight-output-audit-412|"+"|".join(k)).encode()).digest()
            selected=[rows[k] for k in sorted(rows,key=rank)[:(len(rows)+9)//10]]
            audits[fmt+"/"+pop]=dict(observed=len(rows),complete=len(rows)==limit,selected=selected)
    assert nt==checked["total_unique_replies"]==sum(v["observed"] for v in audits.values())
    out.mkdir();audit=dict(observed=nt,sample_n=sum(len(v["selected"]) for v in audits.values()),strata=audits)
    dump(out/"followup-output-audit-private.json",audit)
    fu=dict(protocol_sha256=protocol,source_transport=file.name,transport_gzip_sha256=sha,independent_from_original_acquisition=True,scope="Same frozen requests, post-closure, descriptive only. No changes to original Holm or primary.",total_unique_replies=nt,output_audit_n=audit["sample_n"],formats=results)
    complete=[(fmt,a,v["allviews"]["correct"]) for fmt,t in results.items() for a,v in t["natural"].items() if v["allviews"] is not None]
    peak=max((k[2] for k in complete),default=None);host=original["host_rules"]["question_blind_current_minus_archived"]["correct"]
    fu["best_complete_natural_arm"]=dict(correct=peak,n=133,conditions=[fmt+"/"+a for fmt,a,z in complete if z==peak],host_minus_best=None if peak is None else host-peak)
    final={**original,"post_close_followup":fu}
    if file.name=="provider08-followup.transport":
        from datetime import datetime
        env=rd(C/"env.json");j7=env["reader_job_07"]
        assert j7["provider_status"]=="Completed" and j7["end"] and j7["elapsed_seconds"]>0
        elapsed=int((datetime.fromisoformat(j7["end"].replace("Z","+00:00"))-datetime.fromisoformat(j7["start"].replace("Z","+00:00"))).total_seconds())
        total=env["prior_label_jobs_gpu_seconds"]+env["reader_job_05"]["elapsed_seconds"]+env["reader_job_06"]["elapsed_seconds"]+elapsed
        assert elapsed==j7["elapsed_seconds"] and total==env["cumulative_gpu_seconds"]<=env["allocation_cap_gpu_seconds"]
        final["analysis_compute"]=dict(gpu="NVIDIA A16",accounting="Allocated wall-clock time incl. loading, failed startup, transfer and idle time. Follow-up shared job 07, not billed twice.",allocated_seconds=total,nearest_allocated_minutes=(total+30)//60,approved_max_seconds=env["allocation_cap_gpu_seconds"],final_provider_status="Completed")
    dump(out/"followup-stats.json",fu);dump(out/"stats.json",final)
    # Keep the registered audit byte-for-byte; offer one combined, explicitly partitioned handoff.
    for leaf in ("closed-output-audit-private.json","output-audit-private.json"):
        with (out/leaf).open("xb") as dest:dest.write((original_dir/leaf).read_bytes())
    orig_audit=rd(out/"closed-output-audit-private.json")
    dump(out/"handoff-output-audit-private.json",dict(total_observed=orig_audit["observed_replies"]+nt,total_sampled=orig_audit["sample_n"]+audit["sample_n"],registered_study=orig_audit,post_close_exploratory_study=audit))
    print("source-verified post-closure replies",nt,"private audit",audit["sample_n"],"original preserved",original["total_unique_replies"])
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("mode",choices=["recover","score"]);a.add_argument("args",nargs="+");n=a.parse_args()
    if n.mode=="recover":recover(Path(n.args[0]),n.args[1])
    else:go(*map(Path,n.args))

