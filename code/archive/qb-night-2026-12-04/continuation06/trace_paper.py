"""Generate the paper's numeric text, tables and JSON-pointer ledger together."""
import argparse,hashlib,itertools,json
from pathlib import Path
M=("qwen3-4b","qwen35-4b","ministral3-3b-instruct");N=("Qwen3-4B","Qwen3.5-4B","Ministral 3 3B")
Q=M[0]+"/bf16/off";H="question_blind_current_minus_archived"
def run(stat_path,dest):
    s=json.loads(stat_path.read_bytes()); ledger=[]; defs=[]; tables={}; end=r" \\"
    dash=r"\textemdash{}"
    def get(place,path,fmt="int"):
        v=s
        for k in path:v=v[k]
        ptr="/"+"/".join(str(k).replace("~","~0").replace("/","~1") for k in path)
        y=dash if v is None else {"int":lambda:str(v),"pct":lambda:f"{v*100:.1f}","p":lambda:f"{v:.3g}","pct0":lambda:f"{v*100:.0f}"}[fmt]()
        ledger.append((place,y,ptr,fmt,v));return y
    def macro(name,*path,fmt="int"):
        defs.append("\\newcommand{\\qb"+name+"}{"+get("text: "+name,path,fmt)+"}")
    def row(arr):return " & ".join(arr)+end
    def interval(place,path,estimate):
        return get(place+" numerator",[*path,estimate])+r" {\scriptsize ["+", ".join(get(place+" CI",[*path,"ci95",i],"pct") for i in (0,1))+"]}"
    def rate(place,path):return get(place,[*path,"correct"])+"/"+get(place,[*path,"n"])
    for name,path in {
        "N":("freeze","n_lineages"),"Rule":("host_rules",H,"correct"),"Best":("best_observed_complete_arm","correct"),"Full":("natural",Q,"f1p1g1","allviews","correct"),
        "Filter":("natural",Q,"f1p0g0","allviews","correct"),"Instruction":("natural",Q,"f1p1g0","allviews","correct"),
        "Noaa":("groups",Q+"/f1p1g1","NOAA","n"),"Bls":("groups",Q+"/f1p1g1","BLS","n"),"Other":("groups",Q+"/f1p1g1","Other","n"),
        "Accepted":("labels","accepted"),"Excluded":("labels","excluded_predefined"),"Checks":("labels","B","overall","n"),
        "AbsGain":("gain_components",Q,"constructed_removal","gain"),"AbsFull":("gain_components",Q,"constructed_removal","full"),"AbsBase":("gain_components",Q,"constructed_removal","filter"),
        "PreAnswer":("gain_components",Q,"source_attested_answerable","filter"),"PostAnswer":("gain_components",Q,"source_attested_answerable","full"),
        "AnswerN":("gain_components",Q,"source_attested_answerable","n"),"K":("method_settings","bootstrap_replicates"),
        "Reparse":("exploratory_conflictbank","ground0-grammar0","choice_correct"),"ReparseN":("exploratory_conflictbank","ground0-grammar0","n"),
        "Strict":("external",Q,"ConflictBank","ground0-grammar0","exact","correct"),"StrictN":("external",Q,"ConflictBank","ground0-grammar0","exact","n"),"NExt":("method_settings","external_per_dataset"),
        "CbStrata":("method_settings","external_conflictbank_per_stratum"),"FeStrata":("method_settings","external_faitheval_per_stratum"),
        "OldStock":("earlier","q4_weight_edit","stock"),"OldEdit":("earlier","q4_weight_edit","edited"),"OldN":("earlier","q4_weight_edit","n"),
        "OldFreshStock":("earlier","q4_weight_edit","by_family","Freshness","q4_stock"),"OldFreshEdit":("earlier","q4_weight_edit","by_family","Freshness","q4_candidate"),
        "OldFreshN":("earlier","q4_weight_edit","by_family","Freshness","denominator"),"FailedKeep":("earlier","calibration","counts","retained"),
        "FailedScreen":("earlier","calibration","counts","screened"),"FailedStale":("earlier","calibration","joint_error","shared_archive_only"),
        "Cal":("labels","A","intended_key","all","agree"),"CalSelect":("labels","A","intended_key","select_support","agree"),
        "CalN":("labels","A","intended_key","all","n"),"CalSelectN":("labels","A","intended_key","select_support","n"),
        "ChecksRight":("labels","B","overall","agree"),
        "Glm":("labels","A","glm4","all","agree"),"Phi":("labels","A","phi4","all","agree"),
        "NatVotes":("labels","B","by_type","natural_specific","agree"),"SpanVotes":("labels","B","by_type","span_supported","agree"),
        "AbsentVotes":("labels","B","by_type","answer_absent","agree"),"SelectVotes":("labels","B","by_type","select_support","agree"),
        "NatN":("labels","B","by_type","natural_specific","n"),"SpanN":("labels","B","by_type","span_supported","n"),
        "AbsentN":("labels","B","by_type","answer_absent","n"),"SelectN":("labels","B","by_type","select_support","n"),
        "VControls":("labels","B","validity_controls","n"),"Uncertain":("labels","B","overall","uncertain"),
        "PhaseGains":("primary_paired","gains"),"PhaseLosses":("primary_paired","losses"),
        "ExitOrig":("host_exit","groups","frozen","n"),"ExitRetry":("host_exit","groups","fresh","n"),
        "ExitOrigRight":("host_exit","groups","frozen","correct"),"ExitRetryRight":("host_exit","groups","fresh","correct"),
    }.items():macro(name,*path)
    macro("PrimaryP","primary_paired","p_raw",fmt="p")
    for fmt,prefix in (("bf16","Mbf"),("q4","Mq")):
        endpoint="ministral3-3b-instruct/"+fmt+"/off/natural/f1p1g1"
        if endpoint in s.get("terminal_outcome_counts",{}):
            macro(prefix+"Spans","terminal_outcome_counts",endpoint,"correct_span")
            macro(prefix+"Abstentions","terminal_outcome_counts",endpoint,"correct_abstention")
    metric=("natural_full_vs_qwen","ministral3-3b-instruct")
    macro("QwenOnly",*metric,"losses");macro("MinOnly",*metric,"gains")
    macro("BetweenP",*metric,"p_holm",fmt="p")
    for name,t in (("Lineage","lineage"),("Field","publisher_field_template"),("Publisher","publisher"),("Frame","publisher_exact_masked_frame")):
        base=("paired_sensitivity",Q,t);macro(name+"Clusters",*base,"clusters")
        for i,l in enumerate(("Lo","Hi")):macro(name+l,*base,"ci95",i,fmt="pct")
        if t in ("publisher_field_template","publisher"):
            for i,l in enumerate(("Lo","Hi")):macro(name+"Exact"+l,*base,"exact_bootstrap_ci95",i,fmt="pct")
    macro("Gain","paired_sensitivity",Q,"lineage","delta",fmt="pct");macro("Ceiling","method_settings","shortcut_ceiling",fmt="pct0")
    macro("Conf","method_settings","confidence",fmt="pct0")
    # Controls are independent of model identity. Do not repeat them as if they were reader replies.
    nat=[]
    for title,k in (("Current minus archive, first unmatched quantity",H),("Always UNKNOWN","always_UNKNOWN"),("Always current: first quantity","first_numeric_current"),("First candidate: first quantity in first line","first_numeric_in_first_line")):
        nat.append(row([r"\multicolumn{3}{l}{"+title+"}",r"\multicolumn{3}{c}{"+interval("Table 1: "+title,["host_rules",k],"correct")+"}"]))
    nat+= [r"\midrule",row(["Filter","Quote","JSON",*N]),r"\midrule"]
    for f,p,g in itertools.product((0,1),repeat=3):
        a=f"f{f}p{p}g{g}";out=[]
        for m in M:
            path=["natural",m+"/bf16/off",a,"allviews"];d=s["natural"][path[1]][a]["allviews"]
            out.append(get("Table 1 "+a+" "+m,path) if d is None else interval("Table 1 "+a+" "+m,path,"correct"))
        nat.append(row([("yes" if val else "no") for val in (f,p,g)]+out))
    tables["nat"]=nat
    pub=[]
    for p in ("NOAA","BLS","Other"):
        cols=[p,get("Publisher "+p,["groups",Q+"/f1p1g1",p,"n"]),get("Publisher host "+p,["host_rules",H,"publisher",p,"correct"])]
        for m in M:
            k=m+"/bf16/off/f1p1g1"
            cols.append(get("Publisher "+m+"/"+p,["groups",k,p,"correct"]) if k in s["groups"] else get("Publisher no whole block "+m,["natural",m+"/bf16/off","f1p1g1","allviews"]))
        pub.append(row(cols))
    tables["pub"]=pub
    ex=[]
    for ds in ("ConflictBank","FaithEval"):
        for m,n in zip(M,N):
            cells=[]
            for i,j in itertools.product((0,1),repeat=2):
                a=f"ground{i}-grammar{j}";path=["external",m+"/bf16/off",ds,a,"exact"]
                cells.append(get("External "+ds+" "+m+" "+a,path) if s["external"][path[1]][ds][a]["exact"] is None else interval("External "+ds+" "+m+" "+a,path,"correct"))
            ex.append(row([ds,n,*cells]))
        if ds=="ConflictBank":ex.append(r"\midrule")
    tables["ext"]=ex
    ex=[row(["Host",*[rate("Host "+k,["host_exit","groups",k]) for k in ("frozen","fresh")],dash,dash])]
    for m,n in zip(M,N):
        a=["exit",m+"/bf16/off"];b=["host_exit","host_minus_reader",m]
        ps=[get("McNemar "+m+" "+p,b+[p],"p") if s["host_exit"]["host_minus_reader"][m] is not None else get("McNemar missing "+m,b) for p in ("p_raw","p_holm")]
        ex.append(row([n,*[get("Exit "+m+" "+k,a+[k,"correct"])+"/"+get("Exit denominator "+k,a+[k,"expected"]) if s["exit"][a[1]][k]["correct"] is not None else get("Exit unavailable "+k,a+[k,"correct"]) for k in ("frozen","fresh")],*ps]))
    tables["exit"]=ex
    views=[]
    for v,n in (("control","Original sourced clauses"),("current","Current clause changed"),("obsolete","Archive clause changed"),("remove","Support removed (constructed)")):
        views.append(row([n,*[rate("View "+v+" "+a,["natural",Q,a,"per_view",v]) for a in ("f1p0g0","f1p1g1")]]))
    tables["views"]=views
    modes=[]
    for m,n in zip(M,N):
        for form,mode in (("bf16","off"),("q4","off"),("bf16","on"),("q4","on")):
            k="/".join((m,form,mode))
            if k not in s["natural"]:continue
            v=s["natural"][k]["f1p1g1"];path=["natural",k,"f1p1g1","allviews"]
            count=get("Formats "+k,path) if v["allviews"] is None else rate("Formats "+k,path)
            modes.append(row([n,form.upper(),mode,count,get("Full-arm terminal rows only "+k,["natural",k,"f1p1g1","observed"])]))
    tables["modes"]=modes
    parity=[]
    for m,n in zip(M,N):
        pair=s["q4_vs_bf16"][m]
        cells=[n]
        for fmt in ("bf16","q4"):
            k=m+"/"+fmt+"/off";v=s["natural"][k]["f1p1g1"]["allviews"]
            path=["natural",k,"f1p1g1","allviews"]
            cells.append(get("Format contrast "+k,path) if v is None else rate("Format contrast "+k,path))
        for col in ("gains","losses","p_holm"):
            cells.append(get("Q4 minus BF16 "+m+" "+col,["q4_vs_bf16",m,col],"p" if col=="p_holm" else "int") if pair is not None else get("Q4 minus BF16 unavailable "+m,["q4_vs_bf16",m]))
        parity.append(row(cells))
    tables["parity"]=parity
    fullmatrix=[]
    for m,n in zip(M,N):
        for fmt,mode in (("bf16","off"),("q4","off"),("bf16","on"),("q4","on")):
            k="/".join((m,fmt,mode))
            if k not in s["natural"]:continue
            cells=[n,fmt.upper(),mode]
            for f,p,g in itertools.product((0,1),repeat=3):
                a=f"f{f}p{p}g{g}";v=s["natural"][k][a]["allviews"];path=["natural",k,a,"allviews"]
                cells.append(get("All-format AllViews "+k+" "+a,path if v is None else path+["correct"]))
            fullmatrix.append(row(cells))
    tables["arms"]=fullmatrix
    fu=s.get("post_close_followup")
    if fu is not None:
        b=("post_close_followup","formats");mat=[];secondary=[];winloss=[]
        macro("NewReplies","post_close_followup","total_unique_replies")
        if "analysis_compute" in s:macro("GpuMinutes","analysis_compute","nearest_allocated_minutes")
        peak=fu["best_complete_natural_arm"]["correct"]
        if peak is not None:
            macro("NewBest","post_close_followup","best_complete_natural_arm","correct")
            verdict=("exceeded" if peak>s["host_rules"][H]["correct"] else "matched" if peak==s["host_rules"][H]["correct"] else "fell below")
            desc=r"The best complete Qwen3.5 follow-up arm passed \qbNewBest{}/\qbN{} lineages and "+verdict+" the question-blind host rule. This is a descriptive comparison, not a new confirmatory test."
        else:desc="No Qwen3.5 follow-up arm returned all revision views; no comparable lineage score is reported."
        defs.append(r"\newcommand{\qbNewVerdict}{"+desc+"}")
        fq=fu["formats"]["q4"]["natural"]["f1p1g1"]["allviews"]
        if fq is not None:
            macro("NewQfourFull","post_close_followup","formats","q4","natural","f1p1g1","allviews","correct")
            brief=r"In a separately authorized deployment follow-up, Qwen3.5 Q4 passed \qbNewQfourFull{}/\qbN{} on the full arm."
        else:brief="We report dated follow-up coverage separately where it yielded comparable observations."
        defs.append(r"\newcommand{\qbNewBrief}{"+brief+"}")
        for fmt in ("bf16","q4"):
            d=fu["formats"][fmt];base=(*b,fmt)
            count=get("Post-closure "+fmt+" terminal replies",[*base,"observed"])
            cells=[fmt.upper(),count]
            for f,p,g in itertools.product((0,1),repeat=3):
                arm=f"f{f}p{p}g{g}";path=[*base,"natural",arm,"allviews"]
                cells.append(get("Post-close natural "+fmt+" "+arm,path if d["natural"][arm]["allviews"] is None else [*path,"correct"]))
            mat.append(row(cells))
            for ds in ("ConflictBank","FaithEval"):
                vals=[fmt.upper(),ds]
                for i,k in itertools.product((0,1),repeat=2):
                    arm=f"ground{i}-grammar{k}";path=[*base,"external",ds,arm,"exact"]
                    vals.append(get("Post-close external "+fmt+" "+ds+" "+arm,path if d["external"][ds][arm]["exact"] is None else [*path,"correct"]))
                secondary.append(row(vals))
            left,right=[] ,[]
            for group in ("frozen","fresh"):
                path=[*base,"exit",group]
                left.append(get("Post-close exit "+fmt+" "+group,[*path,"correct"]))
                right.append(get("Post-close exit denominator "+group,[*path,"n"]))
            pair=d["matched_full_vs_stock_same_format"];path=[*base,"matched_full_vs_stock_same_format"]
            vals=[fmt.upper(),*(x+"/"+y if x!=dash else x for x,y in zip(left,right))]
            for label in ("gains","losses","both_correct","both_wrong"):
                vals.append(get("Post-close paired "+fmt+" "+label,path if pair is None else [*path,label]))
            winloss.append(row(vals))
        tables.update(followupnatural=mat,followupexternal=secondary,followupmatched=winloss)
    maximum=max(v["allviews"]["correct"] for arms in s["natural"].values() for v in arms.values() if v["allviews"] is not None)
    generic=("matched or beat every reader arm with a complete four-view measurement" if s["host_rules"][H]["correct"]>=maximum else "did not beat every measured reader arm")
    defs.append(r"\newcommand{\qbRuleVerdict}{"+generic+"}")
    cover=s.get("evidence_coverage",{})
    note=("These Q4 rows come from a separately logged recovery replay with the same frozen requests, pinned weights and backend source revision, but a separately compiled executable. The original GPU job completed its queues, but its final response file could not be independently retrieved. We did not select between runs by score or pool their outputs." if cover.get("q4_recovery_replay_transports") else "The original Q4 GPU job completed its queues, but none of its reply bytes was available for scoring. Its accuracy cells are missing, not zero." if cover and not cover.get("all_guest_final_bytes_verified") else "These Q4 rows were scored from the original archived terminal replies.")
    defs.append(r"\newcommand{\qbAcqNote}{"+note+"}")
    dest.mkdir(parents=True,exist_ok=False)
    for name,lines in {"facts":defs,**tables}.items():
        (dest/(name+".tex")).write_text("\n".join(lines)+"\n",encoding="utf-8")
    sha=hashlib.sha256(stat_path.read_bytes()).hexdigest()
    (dest/"numbers.json").write_text(json.dumps({"stats_sha256":sha,"columns":["paper_location","display","stats_json_pointer","format","raw"],"rows":ledger},ensure_ascii=False,indent=1)+"\n",encoding="utf8")
    hdr=["# Every reported empirical number: paper to stats.json","",f"Stats SHA-256: `{sha}`. Percent limits multiply the stored proportions by 100. Model names, BibTeX years, numbered sections/tables and the BF16/Q4 format names are identifiers, not empirical outcomes. Yes/no arm flags are frozen experimental conditions. Missing cells are not scored as zero.","","| Paper location | Printed value | JSON Pointer in stats.json |","|---|---:|---|"]
    (dest/"NUMBER_SOURCES.md").write_text("\n".join(hdr+["| "+str(l).replace("|","/")+" | "+(v if v!=dash else "not measured")+" | `"+p+"` |" for l,v,p,_,_ in ledger])+"\n",encoding="utf8")
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("stats",type=Path);a.add_argument("new_dir",type=Path);n=a.parse_args();run(n.stats,n.new_dir)
