"""Rebuild the six vector figures and their ledger from the frozen aggregate inputs."""
import hashlib
import json
import operator
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

out = Path(__file__).resolve().parent
project = out.parent.parent
stats = "stats.json"
closed = "acl_submission/revision-tables-closed/b1-b3-numbers.json"
sha = {k: hashlib.sha256((project/k).read_bytes()).hexdigest() for k in (stats, closed)}
assert sha[stats].startswith("c86864897caeca72") and sha[closed].startswith("d34acfa76a8f934e")
src = {k: json.loads((project/k).read_text(encoding="utf-8-sig")) for k in sha}
records = []
def value(fig, label, paths, op="identity", file=stats):
    vals, pointers = [], []
    for path in paths:
        a = src[file]
        for k in path:
            a = a[k]
        vals.append(a)
        pointers.append("/"+"/".join(str(k).replace("~","~0").replace("/","~1") for k in path))
    ops = {"identity": lambda x:x, "count scale":operator.mul, "sum":lambda *x:sum(x),
           "errors":operator.sub, "rate":operator.truediv, "percentage points":lambda x:100*x}
    result = ops[op](*vals)
    records.append(dict(figure=fig,label=label,value=result,operation=op,source=file,pointers=pointers))
    return result

Q,M,P = "Qwen3","Ministral","Qwen3.5"
ids={Q:"qwen3-4b",M:"ministral3-3b-instruct",P:"qwen35-4b"}
colors={Q:"#006BA4",M:"#AA5200",P:"#007558","Rule":"#525252","Host":"#525252"}
series=[(Q,"bf16","off"),(Q,"bf16","on"),(Q,"q4","off"),(M,"bf16","off"),(M,"q4","off"),(P,"q4","off")]
def group(r,f,m):
    return "/".join([ids[r],f,m])
def tag(s):
    r,f,m=s
    return r+" "+f.upper()+"/"+m
def code(arm):
    return arm[1::2]
arms=sorted(src[stats]["natural"][group(*series[0])])
claims={c["label"]:i for i,c in enumerate(src[closed]["claims"])}
def armrow(fig,s,arm):
    r,f,m=s
    base=(("post_close_followup","formats",f,"natural",arm) if r==P else
          ("natural",group(*s),arm))
    path=base+("allviews",)
    name=f"{tag(s)} {code(arm)}"
    if r!=P and src[stats]["natural"][group(*s)][arm]["allviews"] is None:
        assert value(fig,name+" not scored",[path]) is None
        return None
    def get(key):
        if r==P:
            i=claims[f"B1/B2 supplementary Qwen3.5 Q4/off {arm} {key}"]
            v=value(fig,name+" "+key,[("claims",i,"value")],file=closed)
            assert v==src[stats]["post_close_followup"]["formats"][f]["natural"][arm]["allviews"][key]
            return v
        return value(fig,name+" "+key,[path+(key,)])
    y,n=get("correct"),get("n")
    lo,hi=[value(fig,name+" CI "+end,[path+("ci95",i),path+("n",)],"count scale")
           for i,end in enumerate(("lower","upper"))]
    assert 0<=lo<=y+1e-8 and y<=hi+1e-8 and hi<=n+1e-8
    return y,n,lo,hi

plt.rcParams.update({"pdf.fonttype":42,"ps.fonttype":42,"font.family":"DejaVu Sans",
                     "font.size":8,"axes.titlesize":8,"axes.labelsize":8,
                     "xtick.labelsize":7,"ytick.labelsize":7,"axes.spines.top":False,
                     "axes.spines.right":False,"axes.linewidth":.6,"xtick.major.width":.6,
                     "ytick.major.width":.6,"xtick.major.size":2.5,"ytick.major.size":2.5})
def save(fig,name):
    fig.savefig(out/(name+".pdf"),metadata={"CreationDate":None,"ModDate":None,"Creator":"Matplotlib"})
    plt.close(fig)
def grid(ax,axis="y"):
    ax.set_axisbelow(True)
    ax.grid(axis=axis,color=".88",lw=.5)
def err(ax,x,row,color,marker,filled=False):
    y,n,lo,hi=row
    ax.errorbar(x,y,yerr=[[max(0,y-lo)],[max(0,hi-y)]],fmt=marker,color=color,
                mfc=color if filled else "white",mew=.85,ms=3.5,elinewidth=.8,capsize=1.7,
                clip_on=False,zorder=3)
width=3.03
rows={(s,a):armrow(2,s,a) for s in series for a in arms}
n=next(iter(rows.values()))[1]
assert all(row[1]==n for row in rows.values() if row is not None)
rules=[]
for k,label in [("question_blind_current_minus_archived","Question-blind"),("first_numeric_current","Always-current")]:
    p=("host_rules",k)
    y=value(2,label,[p+("correct",)])
    bounds=[value(2,label+" CI "+end,[p+("ci95",i),p+("n",)],"count scale") for i,end in enumerate(("lower","upper"))]
    rules.append((label,y,bounds))
fig,axes=plt.subplots(1,3,figsize=(6.3,2.02),sharey=True)
fig.subplots_adjust(left=.082,right=.99,top=.77,bottom=.27,wspace=.19)
markers={("bf16","off"):"o",("bf16","on"):"^",("q4","off"):"s"}
for ax,r in zip(axes,[Q,M,P]):
    sub=[s for s in series if s[0]==r]
    for j,s in enumerate(sub):
        for x,a in enumerate(arms):
            if rows[s,a] is None:
                continue
            filled=(s==series[0] and code(a) in ("100","111"))
            err(ax,x+(j-(len(sub)-1)/2)*.24,rows[s,a],colors[r],markers[s[1:]],filled)
    for (_,y,_),ls in zip(rules,["-","--"]):
        ax.axhline(y,color=".48",ls=ls,lw=.65)
    ax.set_title(r+(" · post-closure" if r==P else ""),color=colors[r],weight="bold",pad=7)
    ax.set(ylim=(0,n),xlim=(-.5,len(arms)-.5),xticks=range(len(arms)),xticklabels=[code(a) for a in arms],
           yticks=[0,40,80,n])
    ax.tick_params(axis="x",labelrotation=90)
    grid(ax)
axes[0].set_ylabel("Lineages passing")
handles=[Line2D([],[],ls="none",marker=mk,mfc="white",mec=".25",ms=4,label=f.upper()+"/"+m) for (f,m),mk in markers.items()]
handles += [Line2D([],[],color=".45",lw=.8,ls=ls,label=f"{label} {v}") for (label,v,_),ls in zip(rules,["-","--"])]
fig.legend(handles=handles,loc="upper center",bbox_to_anchor=(.52,1.01),ncol=5,fontsize=7,frameon=False,
           columnspacing=1.1,handlelength=1.35,handletextpad=.35)
fig.text(.53,.015,"Arm code (filter, prompt, grammar)",ha="center",fontsize=7.5)
save(fig,"fig2_arms")

fig,ax=plt.subplots(figsize=(width,1.85))
fig.subplots_adjust(left=.21,right=.97,top=.79,bottom=.26)
for j,(k,label) in enumerate([("source_attested_answerable","Answerable"),("constructed_removal","Removals")]):
    base=("gain_components",group(*series[0]),k)
    den=value(3,label+" denominator",[base+("n",)])
    for i,arm in enumerate(["filter","full"]):
        y=value(3,label+" "+arm,[base+(arm,)])
        prop=value(3,label+" "+arm+" proportion",[base+(arm,),base+("n",)],"rate")
        x=j+(i-.5)*.34
        ax.bar(x,prop,width=.3,facecolor="white" if not i else colors[Q],edgecolor=colors[Q],lw=1,
               label=("Filter only" if not i else "Full") if j==0 else None)
        ax.text(x,prop-.055 if prop>.3 else .045,str(y),ha="center",va="top" if prop>.3 else "bottom",
                color="white" if i and prop>.3 else ".15",fontsize=8,weight="bold")
    ax.text(j,-.1,f"{label}\n(n = {den})",ha="center",va="top",transform=ax.get_xaxis_transform(),fontsize=7.5)
ax.set(ylim=(0,1),xlim=(-.53,1.53),xticks=[],yticks=[0,.5,1],ylabel="Fraction correct")
grid(ax)
fig.legend(loc="upper center",ncol=2,frameon=False,fontsize=7.5,handlelength=1.1)
save(fig,"fig3_views")

exitrows=[]
fig,ax=plt.subplots(figsize=(width,2.4))
fig.subplots_adjust(left=.435,right=.895,top=.82,bottom=.19)
for j,s in enumerate([None,series[0],series[1],series[2],series[3],series[4],series[5]]):
    r=s[0] if s else "Host"
    name=tag(s) if s else r
    base=(("host_exit","groups") if not s else ("post_close_followup","formats","q4","exit") if r==P else ("exit",group(*s)))
    counts=[]
    ns=[]
    for i,key in enumerate(["frozen","fresh"]):
        den="observed" if s else "n"
        paths=[base+(key,den),base+(key,"correct")]
        v=value(4,name+" "+key+" errors",paths,"errors")
        counts.append(v)
        ns.append(value(4,name+" "+key+" n",[paths[0]]))
        yy=-j+(.13 if i==0 else -.13)
        fill=not s or s in (series[0],series[3])
        ax.plot(v,yy,marker=["o","s"][i],ms=4.3,ls="none",mec=colors[r],mfc=colors[r] if fill else "white",clip_on=False)
    both=[base+(key,den) for key in ["frozen","fresh"]]
    denom=value(4,name+" combined n",both,"sum")
    total=sum(counts)
    records.append(dict(figure=4,label=name+" total errors",value=total,operation="original n − correct + retry/missing n − correct",source=stats,pointers=[p for x in [base+("frozen",den),base+("frozen","correct"),base+("fresh",den),base+("fresh","correct")] for p in ["/"+"/".join(z.replace("/","~1") for z in x)]]))
    ax.text(1.075,-j,str(total),ha="center",va="center",transform=ax.get_yaxis_transform(),fontsize=8)
    exitrows.append((name,*counts,total))
ax.text(1.075,1.045,f"Total/{denom}",ha="center",transform=ax.transAxes,fontsize=7)
ax.set(yticks=[-i for i in range(len(exitrows))],yticklabels=[r[0].replace("Ministral ","Min. ")+(" *" if r[0].startswith(P) else "") for r in exitrows],
       xlim=(0,max(ns)),ylim=(-len(exitrows)+.55,.55),xlabel="Recorded errors",xticks=[0,ns[0],ns[1]])
grid(ax,"x")
fig.legend(handles=[Line2D([],[],marker=m,color=".35",ms=4,ls="none",label=t) for m,t in [("o",f"Original / {ns[0]}"),("s",f"Retry/missing / {ns[1]}")]],
           loc="upper center",ncol=2,frameon=False,fontsize=7.5)
save(fig,"fig4_exit")

fig,ax=plt.subplots(figsize=(width,2.05))
fig.subplots_adjust(left=.42,right=.97,top=.89,bottom=.22)
sens=[]
for j,(k,label,ci) in enumerate([("lineage","Lineages","ci95"),("publisher_exact_masked_frame","Exact frames","ci95"),
        ("publisher_field_template","Field templates","ci95"),("publisher_field_template","Field, exact","exact_bootstrap_ci95"),("publisher","Publishers","ci95")]):
    base=("paired_sensitivity",group(*series[0]),k)
    g=value(5,label+" groups",[base+("clusters",)])
    y=value(5,label+" difference",[base+("delta",)],"percentage points")
    lo,hi=[value(5,label+" "+end,[base+(ci,i)],"percentage points") for i,end in enumerate(("lower","upper"))]
    sens.append((label,g,y,lo,hi))
    ax.plot([lo,hi],[-j]*2,lw=1.65,color=".57" if j==3 else colors[Q],ls="--" if j==3 else "-")
    ax.plot(y,-j,"o",ms=4,color=colors[Q],mfc="white" if j else colors[Q])
ax.set(yticks=[-i for i in range(len(sens))],yticklabels=[f"{k} ({g})" for k,g,*_ in sens],
       xlim=(0,100),ylim=(-len(sens)+.55,.55),xticks=[0,25,50,75,100],xlabel="Difference (percentage points)")
ax.text(1,1.035,f"Estimate: +{y:.1f}",ha="right",transform=ax.transAxes,fontsize=8)
grid(ax,"x")
save(fig,"fig5_clusters")

fig,ax=plt.subplots(figsize=(width,2.28))
fig.subplots_adjust(left=.19,right=.68,top=.9,bottom=.32)
for r,ss in [(Q,(series[0],series[2])),(M,(series[3],series[4])),(P,(None,series[5]))]:
    pair=[armrow(6,s,arms[-1]) if s else None for s in ss]
    if pair[0]:
        ax.plot([0,1],[row[0] for row in pair],lw=1.05,color=colors[r])
    else:
        missing=value(6,r+" BF16 all-views (not scored)",[("post_close_followup","formats","bf16","natural",arms[-1],"allviews")])
        assert missing is None
        ax.plot(.14,-.34,"o",transform=ax.transAxes,ms=4,mfc="white",mec=colors[r],clip_on=False)
        ax.text(.22,-.34,"Qwen3.5 BF16: no predictions",transform=ax.transAxes,fontsize=7,va="center",color=colors[r])
    for x,row in enumerate(pair):
        if row:
            err(ax,x,row,colors[r],"s" if r==P else "o")
            if x==0:
                ax.annotate(str(row[0]),(x,row[0]),xytext=(5,-8) if r==Q else (-7,5),textcoords="offset points",fontsize=7,color=colors[r])
    ax.annotate(f"{r}  {pair[1][0]}",(1,pair[1][0]),xytext=(6,5 if r==P else -6 if r==Q else 0),
                textcoords="offset points",va="center",fontsize=7.5,color=colors[r],annotation_clip=False)
ax.set(xlim=(-.12,1.05),xticks=[0,1],xticklabels=["BF16/off","Q4/off"],ylim=(0,n),yticks=[0,40,80,n],ylabel="Lineages passing")
grid(ax)
save(fig,"fig6_stack")

fig,ax=plt.subplots(figsize=(width,1.85))
fig.subplots_adjust(left=.31,right=.97,top=.76,bottom=.27)
names=[]
for j,pub in enumerate(["NOAA","BLS","Other"]):
    for i,r in enumerate(["Rule",Q,M]):
        base=(("host_rules","question_blind_current_minus_archived","publisher",pub) if r=="Rule" else
              ("groups",group(r,"bf16","off")+"/"+arms[-1],pub))
        y=value(7,pub+" "+r+" correct",[base+("correct",)])
        den=value(7,pub+" "+r+" n",[base+("n",)])
        ax.plot(y,-j+(.23-i*.23),marker=["D","o","s"][i],ms=4.3,mec=colors[r],mfc="white",clip_on=False)
    names.append(f"{pub} ({den})")
ax.set(ylim=(-2.48,.48),xlim=(0,max(src[stats]["freeze"]["by_source"].values())),yticks=[0,-1,-2],yticklabels=names,
       xticks=[0,20,40,60],xlabel="Lineages passing")
grid(ax,"x")
fig.legend(handles=[Line2D([],[],ls="none",marker=m,mec=colors[r],mfc="white",ms=4,label=r)
           for r,m in zip(["Rule",Q,M],"Dos")],loc="upper center",ncol=3,columnspacing=.7,handletextpad=.25,frameon=False,fontsize=7.5)
save(fig,"fig7_publishers")

(out/"fig_data.json").write_text(json.dumps({"input_sha256":sha,"records":records},ensure_ascii=False,indent=2)+"\n",encoding="utf8")
ledger=["# Figure number sources","", "RFC 6901 pointers refer to the two frozen input files. Axes and style constants are not observations.","",
        "| Fig. | Quantity | Value | Operation | File | JSON pointers |","|---:|---|---:|---|---|---|"]
for a in records:
    ledger.append("| {} | {} | {} | {} | `{}` | {} |".format(a["figure"],a["label"],json.dumps(a["value"]),a["operation"],a["source"],"; ".join("`"+p+"`" for p in a["pointers"])))
(out/"NUMBER_SOURCES.md").write_text("\n".join(ledger)+"\n",encoding="utf8")
def fmt(v):
    return f"{v:.8f}".rstrip("0").rstrip(".")
def latexrow(cells):
    return " & ".join(map(str,cells))+r" \\"
t=[r"\begin{table*}[t]\centering\small",r"\begin{tabular}{lrrrrrr}\toprule",
   latexrow(["Arm","Q3 BF/off","Q3 BF/on","Q3 Q4/off","Min. BF/off","Min. Q4/off","Q3.5 Q4/off"]),r"\midrule"]
for arm in arms:
    cells=[code(arm)]
    for s in series:
        if rows[s,arm] is None:
            cells.append("---")
            continue
        y,_,lo,hi=rows[s,arm]
        cells.append(f"{y} [{fmt(lo)}, {fmt(hi)}]")
    t.append(latexrow(cells))
t.extend([r"\bottomrule\end{tabular}",r"\caption{All-views passes with reported 95\% lineage-bootstrap intervals on the count scale. BF denotes BF16; Q3 and Q3.5 denote Qwen3 and Qwen3.5. Q3.5 Q4/off is post-closure. Denominator: "+str(n)+". Reference lines: "+"; ".join(f"{label} {y} [{fmt(b[0])}, {fmt(b[1])}]" for label,y,b in rules)+r".}\label{tab:figure-arm-intervals}\end{table*}",
          r"\begin{table}[t]\centering\small\begin{tabular}{lrrr}\toprule",latexrow(["Condition","Orig.","Retry","Total"]),r"\midrule"])
t.extend(latexrow(row) for row in exitrows)
t.extend([r"\bottomrule\end{tabular}\caption{Exit errors in original and retry/missing checks. Qwen3.5 Q4 is post-closure.}\label{tab:figure-errors}\end{table}"])
(out.parent/"figure-exact.tex").write_text("\n".join(t)+"\n",encoding="utf8")
