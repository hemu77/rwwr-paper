"""Regrade the intact CPU/A16 observations; report drift by the same input, not a pooled leaderboard."""
import argparse
import collections
import csv
import hashlib
import io
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
KIT = ROOT.parent / "binding_gpu_2026_11_06"
sys.path.insert(0, str(KIT))
from grade import corpus, lead_values, score


def unique(rows, key):
    result={key(r):r for r in rows}
    if len(result)!=len(rows): raise ValueError("duplicate case/arm")
    return result


def compare(paper):
    gpu=paper["output_files"]
    m=paper["results_sha256"]
    assert gpu["COMPLETE.json"]==m and set(gpu)==set(m)|{"COMPLETE.json"}
    for n,h in m.items():
        body=("".join(json.dumps(r)+"\n" for r in gpu[n]) if n.endswith(".jsonl") else json.dumps(gpu[n],indent=2))
        assert hashlib.sha256(body.encode()).hexdigest()==h,("original cloud bytes",n)
    if paper["format"]==3:
        assert len(m)==13
        for split in ("transfer","lockbox"):
            w=gpu[f"{split}-stock.device-evidence.json"]
            assert (not w["baseline_compute_pids"] and w["container_exe_matched"] and w["host_context_gone_after_owned_exit"]
                    and w["offloaded_layers"]==w["available_layers"]>0 and w["allocated_mib_at_health"]>=1024)
    else:
        assert len(m)==11
    cpu=KIT/"cpu-dress-rehearsal"
    assert paper["metadata"]["gguf_sha256"]==json.loads((cpu/"hardware.json").read_text())["parent_sha256"]
    table={}; paired=[]; differences=[]; fits=[]
    for split in ("transfer","lockbox"):
        gold=corpus(split)
        cb=unique([json.loads(s) for s in (cpu/f"{split}-stock.jsonl").read_text().splitlines()],lambda r:(r["id"],r["arm"]))
        gb=unique(gpu[f"{split}-stock.jsonl"],lambda r:(r["id"],r["arm"]))
        assert gb.keys()==cb.keys()=={(i,a) for i in gold for a in ("prose","lookup")}
        for arm in ("prose","lookup"):
            rates={}; flip=collections.Counter(); raw_match=0; value_match=0
            for host,rows,scores in [("cpu",cb,json.loads((cpu/f"{split}-scores.json").read_text())),
                                      ("cuda",gb,gpu[f"{split}-scores.json"])]:
                cur=[rows[i,arm] for i in gold]
                for strict in (True,False):
                    k="stock-"+arm+("" if strict else "-lead")
                    graded=score(gold,[(r["id"],r["values"] if strict else lead_values(r)) for r in cur])
                    assert graded==scores[k]
                ms=[r["ms"] for r in cur]; assert all(np.isfinite(x) and x>0 for x in ms)
                rates[host]={"lead":graded,"strict_exact":scores["stock-"+arm]["exact_pairs"],"ms_median":float(np.median(ms)),
                             "ms_p95":float(np.percentile(ms,95)),"nonterminal":sum(r["finish"]!="stop" for r in cur)}
            for i,g in gold.items():
                c,b=cb[i,arm],gb[i,arm]
                assert c["model_sha256"]==b["model_sha256"]==paper["metadata"]["gguf_sha256"]
                assert c["input_sha256"]==b["input_sha256"] and (c["device"],b["device"])==("cpu","cuda")
                cp,gp=lead_values(c),lead_values(b)
                raw_match+=int((c["answer"],c["finish"])==(b["answer"],b["finish"]))
                value_match+=int(cp==gp)
                flag=("correct" if cp==g else "not_exact")+"_to_"+("correct" if gp==g else "not_exact")
                flip[flag]+=1
                if cp!=gp: differences.append(dict(split=split,id=i,arm=arm,gold=g,cpu=cp,cuda=gp))
                paired.append(dict(split=split,id=i,arm=arm,cpu_ms=c["ms"],cuda_ms=b["ms"],outcome=flag))
            table[f"{split}/{arm}"]={**rates,"paired":dict(flip),"identical_raw":raw_match,"identical_leads":value_match}
        for seed in (1701,1747,1867):
            c=json.loads((cpu/f"{split}-{seed}.json").read_text())
            b=gpu[f"{split}-{seed}.json"]
            assert c["seed"]==b["seed"]==seed and c["input_sha256"]==b["input_sha256"] and c["script_sha256"]==b["script_sha256"]
            pred=lambda z:{r["id"]:[s["value"] for s in r["sources"]] for r in z["predictions"]}
            cc,bb=pred(c),pred(b); assert cc.keys()==bb.keys()==gold.keys()
            grade=score(gold,list(bb.items())); assert grade==gpu[f"{split}-scores.json"][f"ranker-cuda-{seed}"]
            fits.append(dict(split=split,seed=seed,cpu_exact=score(gold,list(cc.items()))["exact_pairs"],cuda=grade,
                             matching_leads=sum(cc[i]==bb[i] for i in gold),cpu_s=c["seconds"],cuda_s=b["seconds"],
                             cuda_validation=b["validation_correct"],cuda_validation_n=b["validation_n"]))
    telemetry=list(csv.DictReader(io.StringIO(paper["telemetry_csv"])))
    assert telemetry and all(float(b["unix_s"])>=float(a["unix_s"]) for a,b in zip(telemetry,telemetry[1:]))
    def stats(key):
        values=[]
        for r in telemetry:
            try: values.append(float(r[key]))
            except (TypeError,ValueError): pass
        return {"valid":len(values),"min":min(values,default=None),"peak":max(values,default=None)}
    return dict(stock=table,selectors=fits,changed_leads=differences,paired_latency=paired,
                resources={"sample_rows":len(telemetry),"seconds_observed":round(float(telemetry[-1]["unix_s"])-float(telemetry[0]["unix_s"]),3),
                           **{k:stats(k) for k in ("device_memory_mib","power_w","temperature_c","gpu_util_percent")}})


def figure(result,dest):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    data=result["paired_latency"]
    fig,(ax,bx)=plt.subplots(1,2,figsize=(11.4,4.6),layout="constrained",gridspec_kw={"width_ratios":[1,1.13]})
    fig.suptitle("EDITH field binding  |  matched hardware replication",ha="left",x=.02,fontweight="bold")
    vals=[r[k]/1000 for r in data for k in ("cpu_ms","cuda_ms")]
    lo,hi=min(vals)*.8,max(vals)*1.2
    for a,color,marker in (("prose","#22668A","o"),("lookup","#C15524","^")):
        g=[r for r in data if r["arm"]==a]
        ax.scatter([r["cpu_ms"]/1000 for r in g],[r["cuda_ms"]/1000 for r in g],s=23,c=color,marker=marker,alpha=.8,label=a)
    ax.plot([lo,hi],[lo,hi],color=".45",linestyle=":",linewidth=1,label="equal time")
    ax.set(xscale="log",yscale="log",xlim=(lo,hi),ylim=(lo,hi),xlabel="Laptop CPU, seconds per call (log)",ylabel="A16, seconds per call (log)",title="A    Same prompt on both systems")
    ax.legend(frameon=False,fontsize=8); ax.grid(alpha=.13)
    from matplotlib.patches import Patch
    keys=["correct_numeric","correct_abstain","wrong_numeric","unnecessary_abstain","invalid"]
    colors=["#207470","#9AC8BF","#CB5729","#D5C6A1","#66697C"]
    patterns=["","","//","..","xx"]
    labels=["Correct number","Correct unknown","Wrong number","Needless unknown","Unparsed"]
    rows=[("Qwen · prose",result["stock"]["lockbox/prose"]["cuda"]["lead"]),
          ("Qwen · lookup",result["stock"]["lockbox/lookup"]["cuda"]["lead"]),
          ("Selector · seed 1701",next(f["cuda"] for f in result["selectors"] if f["split"]=="lockbox" and f["seed"]==1701))]
    for i,(_,r) in enumerate(rows):
        left=0
        for k,c,pat in zip(keys,colors,patterns):
            v=r[k]
            if v:
                bx.barh(i,v,left=left,color=c,hatch=pat,edgecolor="white",height=.57)
                bx.text(left+v/2,i,str(v),ha="center",va="center",fontsize=9,color="white" if c in (colors[0],colors[2],colors[4]) else "#252525")
            left+=v
        assert left==24
    bx.set(yticks=range(len(rows)),yticklabels=[n for n,_ in rows],xlim=(0,24),xticks=[0,6,12,18,24],
           xlabel="Source decisions on final 12 pairs (n = 24)",title="B    What the returned answers got right")
    bx.invert_yaxis()
    bx.legend([Patch(facecolor=c,hatch=h,edgecolor="white") for c,h in zip(colors,patterns)],labels,
              loc="upper center",bbox_to_anchor=(.48,-.17),ncol=2,frameon=False,fontsize=8)
    for axis in (ax,bx): axis.spines[["right","top"]].set_visible(False)
    for suffix in ("png","svg"):
        fig.savefig(dest/f"paired-replication.{suffix}",dpi=180)
    plt.close(fig)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("paper",type=Path);p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    result=compare(json.loads(args.paper.read_text(encoding="utf-8")))
    args.out.mkdir(parents=True,exist_ok=False)
    (args.out/"paired-analysis.json").write_text(json.dumps(result,indent=2))
    figure(result,args.out)
    print(json.dumps({k:(v["cpu"]["lead"]["exact_pairs"],v["cuda"]["lead"]["exact_pairs"]) for k,v in result["stock"].items()}))
    print(result["resources"])
