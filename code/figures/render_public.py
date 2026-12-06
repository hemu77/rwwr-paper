"""Rebuild the four vector data figures and their ledger from the frozen aggregate input.

Figure numbers recorded here are the printed numbers in the paper
(3 arms, 4 clusters, 5 exits, 6 stacks in the appendix). All values come from stats.json.
"""
import hashlib
import json
import operator
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch

import os
out = Path(os.environ["RWWR_FIGURE_OUT"]).resolve()
out.mkdir(parents=True,exist_ok=True)
project = Path(__file__).resolve().parents[2]/"results"/"frozen"
texdir = out/"tables"
texdir.mkdir(exist_ok=True)
stats = "stats.public.json"
sha = {stats: hashlib.sha256((project/stats).read_bytes()).hexdigest()}
assert sha[stats] == "133651d3cf0aaaaf092da32634a78465d9a7c7500a8ab44d6efb24fac84d2a54"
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
# Reader hues validated with the dataviz palette checker (all pairs, CVD-safe, >=3:1 on white); host and rules are grey.
colors={Q:"#1b66c4",M:"#d95f1e",P:"#00957a","Rule":"#3a3a3a","Host":"#3a3a3a"}
series=[(Q,"bf16","off"),(Q,"bf16","on"),(Q,"q4","off"),(M,"bf16","off"),(M,"q4","off"),(P,"q4","off")]
def group(r,f,m):
    return "/".join([ids[r],f,m])
def tag(s):
    r,f,m=s
    return r+" "+f.upper()+"/"+m
def code(arm):
    return arm[1::2]
arms=sorted(src[stats]["natural"][group(*series[0])])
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
        return value(fig,name+" "+key,[path+(key,)])
    y,n=get("correct"),get("n")
    lo,hi=[value(fig,name+" CI "+end,[path+("ci95",i),path+("n",)],"count scale")
           for i,end in enumerate(("lower","upper"))]
    assert 0<=lo<=y+1e-8 and y<=hi+1e-8 and hi<=n+1e-8
    return y,n,lo,hi

plt.rcParams.update({"pdf.fonttype":42,"ps.fonttype":42,"font.family":"Liberation Sans",
                     "font.size":8,"axes.titlesize":8,"axes.labelsize":8,
                     "xtick.labelsize":7,"ytick.labelsize":7,"axes.spines.top":False,
                     "axes.spines.right":False,"axes.linewidth":.6,"xtick.major.width":.6,
                     "ytick.major.width":.6,"xtick.major.size":2.5,"ytick.major.size":2.5})
def save(fig,name):
    for d in (out,texdir):
        fig.savefig(d/(name+".pdf"),metadata={"CreationDate":None,"ModDate":None,"Creator":"Matplotlib"})
    plt.close(fig)
def grid(ax,axis="y"):
    ax.set_axisbelow(True)
    ax.grid(axis=axis,color=".88",lw=.5)
INK,MUTE,TRACK="#1a1a1a","#6b6b6b","#e9e9e9"
def tint(c,a=.22):
    import matplotlib.colors as mc
    r,g,b=mc.to_rgb(c)
    return (1-a+a*r,1-a+a*g,1-a+a*b)
def bare(ax):
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(left=False,bottom=False,labelleft=False,labelbottom=False)
def notrun(ax,x0,x1,y,h,text="not run",fs=7):
    """An unmeasured grid cell: hatched, dashed outline and words. Never a zero.

    Hatching and dashed outlines mean "not run" and nothing else. Only use this where length encodes nothing;
    on a count axis an unmeasured row is plain italic text (notrun_text)."""
    ax.add_patch(Rectangle((x0,y-h/2),x1-x0,h,facecolor="white",edgecolor="#9a9a9a",hatch="////",lw=.6,ls=(0,(3,2)),zorder=2))
    ax.text((x0+x1)/2,y,text,ha="center",va="center",fontsize=fs,color=INK,style="italic",zorder=4,
            bbox=dict(facecolor="white",edgecolor="none",pad=1.2))
from matplotlib.patches import Rectangle
import matplotlib.patheffects as pe
NOTE="#5f5f5f"
def notrun_text(ax,x,y,text):
    ax.text(x,y,text,ha="left",va="center",fontsize=7,color=NOTE,style="italic",zorder=4)
def whisker(ax,v,lo,hi,y,color=INK,cap=2):
    """95% limits as a capped line with a white halo, so it shows on a dark bar and on white alike."""
    if hi<=lo:
        return
    eb=ax.errorbar(v,y,xerr=[[v-lo],[hi-v]],fmt="none",ecolor=color,elinewidth=1.0,capsize=cap,capthick=1.0,zorder=6)
    for art in list(eb[1])+list(eb[2]):
        art.set_path_effects([pe.Stroke(linewidth=2.2,foreground="white"),pe.Normal()])
        art.set_clip_on(False)
width=3.03

# ---- Figure 3: all-views passes; the rule against every reader configuration ----
FA=3
rows={(s,a):armrow(FA,s,a) for s in series for a in arms}
n=next(iter(rows.values()))[1]
assert all(row[1]==n for row in rows.values() if row is not None)
rules=[]
for k,label in [("question_blind_current_minus_archived","Question-blind"),("first_numeric_current","Always-current")]:
    p=("host_rules",k)
    y=value(FA,label,[p+("correct",)])
    bounds=[value(FA,label+" CI "+end,[p+("ci95",i),p+("n",)],"count scale") for i,end in enumerate(("lower","upper"))]
    rules.append((label,y,bounds))
full=arms[-1]
assert code(full)=="111" and [code(a) for a in arms]==["000","001","010","011","100","101","110","111"]
names={series[0]:"Qwen3 · BF16",series[1]:"Qwen3 · BF16, thinking on",series[2]:"Qwen3 · Q4",
       series[3]:"Ministral · BF16",series[4]:"Ministral · Q4",series[5]:"Qwen3.5 · Q4"}
main=sorted(series[:5],key=lambda s:(-rows[s,full][0],series.index(s)))
# Rows: (kind, label, series or rule). Rules first, main-study readers sorted by full-arm passes, follow-up apart.
layout=[("rule","Rule: question-blind",rules[0]),("rule","Rule: always-current",rules[1])]
layout+=[("reader",names[s],s) for s in main]
layout+=[("follow",names[series[5]],series[5]),("missing","Qwen3.5 · BF16",None)]
ypos,y=[],0.0
for i,(kind,_,_) in enumerate(layout):
    if i and kind!=layout[i-1][0] and kind in ("reader","follow"):
        y-=.98
    ypos.append(y); y-=1
FH=3.22
fig=plt.figure(figsize=(6.3,FH))
LEFT,MAT0,MAT1,BAR0,BAR1=.012,.262,.572,.602,.925
BOT,TOP=.11,.735
axm=fig.add_axes((MAT0,BOT,MAT1-MAT0,TOP-BOT)); axb=fig.add_axes((BAR0,BOT,BAR1-BAR0,TOP-BOT))
ylim=(ypos[-1]-.6,.6)
for ax in (axm,axb):
    ax.set_ylim(*ylim)
axm.set_xlim(-.5,6.5); bare(axm)
axb.set_xlim(0,n)
for sp in ("left","top","right"):
    axb.spines[sp].set_visible(False)
axb.tick_params(left=False,labelleft=False)
axb.set_xticks([0,50,100,n]); axb.set_xlabel(f"Lineages passing all four views (of {n})",fontsize=7.5)
axb.set_axisbelow(True); axb.grid(axis="x",color=".9",lw=.5)
H=.66
def gy(yy):
    return BOT+(TOP-BOT)*(yy-ylim[0])/(ylim[1]-ylim[0])
for (kind,label,item),yy in zip(layout,ypos):
    fig.text(LEFT,gy(yy),label,ha="left",va="center",fontsize=7.5,color=INK,
             weight="bold" if label.endswith("question-blind") else "normal")
    if kind=="rule":
        label_,v,(lo,hi)=item
        top=label.endswith("question-blind")
        axb.barh(yy,v,height=H,color=colors["Rule"] if top else "#a9a9a9",zorder=3)
        whisker(axb,v,lo,hi,yy)
        axb.text(n+4,yy,str(v),ha="left",va="center",fontsize=8.5 if top else 7.5,weight="bold" if top else "normal",color=INK,clip_on=False)
        axm.text(3,yy,"no model; never reads the question" if top else "no model; current record only",
                 ha="center",va="center",fontsize=7,color=NOTE,style="italic")
        continue
    if kind=="missing":
        missing=value(FA,"Qwen3.5 BF16/off 111 (not scored)",[("post_close_followup","formats","bf16","natural",full,"allviews")])
        assert missing is None
        notrun(axm,-.46,6.46,yy,H)                      # grid cells carry no length
        notrun_text(axb,2,yy,"not run (never served)")   # no mark on the count axis
        continue
    s=item; c=colors[s[0]]
    # Seven arm cells, then the full arm as a bar.
    x=0
    while x<7:
        if rows[s,arms[x]] is None:
            x1=x
            while x1<7 and rows[s,arms[x1]] is None:
                x1+=1
            notrun(axm,x-.46,x1-1+.46,yy,H,"not run",7)
            x=x1; continue
        v=rows[s,arms[x]][0]
        axm.add_patch(Rectangle((x-.46,yy-H/2),.92,H,facecolor=tint(c,.30) if v else "#f3f3f3",edgecolor="none",zorder=2))
        axm.text(x,yy,str(v),ha="center",va="center",fontsize=7.5 if v else 7,weight="bold" if v else "normal",
                 color=INK if v else "#8a8a8a",zorder=3)
        x+=1
    v,_,lo,hi=rows[s,full]
    if kind=="follow":
        # Follow-up: measured, but secondary. Light tint and a solid outline; hatching is kept for "not run".
        axb.barh(yy,v,height=H,facecolor=tint(c,.22),edgecolor=c,lw=.8,zorder=3)
        axb.text(v-4,yy,"follow-up, outside the main comparison",ha="right",va="center",fontsize=7,color=INK,style="italic",zorder=4)
    else:
        axb.barh(yy,v,height=H,color=c,zorder=3)
    whisker(axb,v,lo,hi,yy)
    axb.text(n+4,yy,str(v),ha="left",va="center",fontsize=7.5,color=INK,clip_on=False)
# Group captions, with a rule between the main study and the follow-up.
fig.text(LEFT,gy(ypos[2]+.84),"Readers, main study",fontsize=7,color=NOTE,va="center")
fig.text(LEFT,gy(ypos[7]+.84),"Follow-up, run after the main study closed",fontsize=7,color=NOTE,va="center")
fig.add_artist(Line2D([LEFT,.988],[gy(ypos[6]-.60)]*2,color="#bbbbbb",lw=.6))
# The rule's level carried down the main-study rows only; drawn under the whiskers.
axb.plot([rules[0][1]]*2,[ypos[0]-H/2,ypos[6]-H/2],color=colors["Rule"],lw=.8,ls=(0,(2,2)),zorder=2)
# Column header: which of the three settings is on.
hy=[.905,.850,.795]
for lab,yy in zip(["Host filter (archive hidden)","Quote-or-abstain instruction","Decoding grammar"],hy):
    fig.text(MAT0-.012,yy,lab,ha="right",va="center",fontsize=7,color=INK)
def fx(x):
    return MAT0+(MAT1-MAT0)*(x+.5)/7
def dot(x,yy,on):
    fig.patches.append(matplotlib.patches.Ellipse((x,yy),.0125,.0125*6.3/FH,transform=fig.transFigure,
                       facecolor=INK if on else "white",edgecolor=INK if on else "#9a9a9a",lw=.7))
for x,a in enumerate(arms[:7]):
    cc=code(a)
    for bit,yy in zip(cc,hy):
        dot(fx(x),yy,bit=="1")
    fig.text(fx(x),.757,cc,ha="center",va="center",fontsize=7,color=NOTE,family="Liberation Mono")
for yy in hy:
    dot(BAR0+.016,yy,True)
fig.text(BAR0+.034,hy[1],"all three on",ha="left",va="center",fontsize=7,color=INK)
fig.text(BAR0,.757,"111",ha="left",va="center",fontsize=7,color=NOTE,family="Liberation Mono")
fig.text((MAT0+MAT1)/2,.985,"Other seven arms: count per arm",ha="center",va="top",fontsize=7.5,color=INK,weight="bold")
fig.text(BAR0,.985,"Full arm: count as a bar, with 95% limits",ha="left",va="top",fontsize=7.5,color=INK,weight="bold")
fig.text(MAT0-.012,.985,"Settings on (filled dot)",ha="right",va="top",fontsize=7,color=NOTE)
save(fig,"fig2_arms")

# ---- Sensitivity of the primary difference to the resampling unit ----
FC=4
fig,ax=plt.subplots(figsize=(width,1.86))
fig.subplots_adjust(left=.385,right=.715,top=.83,bottom=.205)
sens=[]
SENS="#7fa6dc"   # mid-tone of the Qwen3 hue; survives greyscale print
for j,(k,label,ci,method) in enumerate([("lineage","lineages","ci95","bootstrap, preregistered"),
        ("publisher_exact_masked_frame","question frames","ci95","bootstrap"),
        ("publisher_field_template","field templates","exact_bootstrap_ci95","all resamples enumerated"),
        ("publisher","publishers","exact_bootstrap_ci95","all resamples enumerated")]):
    base=("paired_sensitivity",group(*series[0]),k)
    g=value(FC,label+" groups",[base+("clusters",)])
    y=value(FC,label+" difference",[base+("delta",)],"percentage points")
    lo,hi=[value(FC,label+" "+end,[base+(ci,i)],"percentage points") for i,end in enumerate(("lower","upper"))]
    sens.append((label,g,y,lo,hi))
    c=colors[Q] if j==0 else SENS
    ax.plot([lo,hi],[-j]*2,lw=3.6,color=c,solid_capstyle="butt",zorder=2)
    for end in (lo,hi):   # end caps, so a short interval still reads as an interval
        ax.plot([end,end],[-j-.2,-j+.2],lw=1.1,color=c,solid_capstyle="butt",zorder=2)
    ax.text(1.04,-j,f"[{lo:.1f}, {hi:.1f}]",transform=ax.get_yaxis_transform(),ha="left",va="center",fontsize=7.5,
            color=INK,weight="bold" if j==0 else "normal")
    ax.text(-.04,-j+.17,f"{g} {label}",transform=ax.get_yaxis_transform(),ha="right",va="center",fontsize=7.5,color=INK,
            weight="bold" if j==0 else "normal")
    ax.text(-.04,-j-.2,method,transform=ax.get_yaxis_transform(),ha="right",va="center",fontsize=6.5,color=NOTE)
assert sorted((s[1] for s in sens),reverse=True)==[s[1] for s in sens] and len({round(s[2],6) for s in sens})==1
ax.axvline(y,color=INK,lw=.9,zorder=3)
ax.text(y,.62,f"observed +{y:.1f}",ha="right",va="bottom",fontsize=7.5,color=INK)
ax.text(-.04,.62,"Resampled unit",transform=ax.get_yaxis_transform(),ha="right",va="bottom",fontsize=7,color=NOTE)
ax.text(1.04,.62,"95% interval",transform=ax.get_yaxis_transform(),ha="left",va="bottom",fontsize=7,color=NOTE)
ax.set(xlim=(0,100),ylim=(-len(sens)+.5,.5),xticks=[0,50,100],yticks=[],xlabel="Full minus filter-only (points)")
ax.spines["left"].set_visible(False)
grid(ax,"x")
save(fig,"fig5_clusters")

# ---- Wrong verdicts on recorded exits ----
FE=5
exitrows=[]
order=[None,series[0],series[1],series[2],series[3],series[4],series[5]]
enames={None:"Host lookup",series[0]:"Qwen3 BF16",series[1]:"Qwen3 BF16 (thinking)",series[2]:"Qwen3 Q4",
        series[3]:"Ministral BF16",series[4]:"Ministral Q4",series[5]:"Qwen3.5 Q4 (follow-up)"}
for s in order:
    r=s[0] if s else "Host"
    name=tag(s) if s else r
    base=(("host_exit","groups") if not s else ("post_close_followup","formats","q4","exit") if r==P else ("exit",group(*s)))
    counts,ns=[],[]
    den="observed" if s else "n"
    for key in ["frozen","fresh"]:
        paths=[base+(key,den),base+(key,"correct")]
        counts.append(value(FE,name+" "+key+" errors",paths,"errors"))
        ns.append(value(FE,name+" "+key+" n",[paths[0]]))
    both=[base+(key,den) for key in ["frozen","fresh"]]
    denom=value(FE,name+" combined n",both,"sum")
    total=sum(counts)
    records.append(dict(figure=FE,label=name+" total errors",value=total,operation="original n − correct + retry/missing n − correct",source=stats,pointers=[p for x in [base+("frozen",den),base+("frozen","correct"),base+("fresh",den),base+("fresh","correct")] for p in ["/"+"/".join(z.replace("/","~1") for z in x)]]))
    exitrows.append((s,counts,ns,total,denom))
assert len({tuple(r[2]) for r in exitrows})==1 and len({r[4] for r in exitrows})==1
ns,denom=exitrows[0][2],exitrows[0][4]
# Host first, main-study readers by total (fewest first), the follow-up apart at the bottom.
exitrows=([r for r in exitrows if r[0] is None]
          +sorted([r for r in exitrows if r[0] and r[0][0]!=P],key=lambda r:(r[3],order.index(r[0])))
          +[r for r in exitrows if r[0] and r[0][0]==P])
enames[series[5]]="Qwen3.5 Q4"
eypos=[-j-(1.05 if (r[0] and r[0][0]==P) else 0) for j,r in enumerate(exitrows)]
fig=plt.figure(figsize=(width,2.56))
GAP=3.2; X1=ns[0]+GAP
AB,AH=.03,.80
ax=fig.add_axes((.425,AB,.415,AH))
ax.set_xlim(0,X1+ns[1]); ax.set_ylim(eypos[-1]-.5,.55); bare(ax)
def ey(yy):
    return AB+AH*(yy-ax.get_ylim()[0])/(ax.get_ylim()[1]-ax.get_ylim()[0])
H=.6; XB=X1+ns[1]+8.2
for (s,counts,_,total,_),yy in zip(exitrows,eypos):
    r=s[0] if s else "Host"; c=colors[r]
    prereg=s in (series[0],series[3])
    fig.text(.012,ey(yy),enames[s],ha="left",va="center",
             fontsize=7.5,color=INK,weight="bold" if (prereg or not s) else "normal")
    for x0,v,d in [(0,counts[0],ns[0]),(X1,counts[1],ns[1])]:
        ax.add_patch(Rectangle((x0,yy-H/2),d,H,facecolor="#f4f4f4",edgecolor="#b5b5b5",lw=.5,zorder=1))
        if v:
            if r==P:   # follow-up: light tint, solid outline (hatching is kept for "not run")
                ax.add_patch(Rectangle((x0,yy-H/2),v,H,facecolor=tint(c,.22),edgecolor=c,lw=.8,zorder=2))
            else:
                ax.add_patch(Rectangle((x0,yy-H/2),v,H,facecolor=c,edgecolor="none",zorder=2))
        ax.text(x0+v+.9,yy,str(v),ha="left",va="center",fontsize=7.5,color=INK,weight="bold" if not s else "normal",zorder=3)
    ax.text(XB,yy,str(total),ha="right",va="center",fontsize=8,color=INK,weight="bold",clip_on=False)
for x0,d,t in [(0,ns[0],"Original"),(X1,ns[1],"Retry/missing")]:
    ax.text(x0,.74,f"{t}\nof {d}",ha="left",va="bottom",fontsize=7.2,color=INK,linespacing=1.15)
ax.text(XB,.74,f"Both\nof {denom}",ha="right",va="bottom",fontsize=7.2,color=INK,linespacing=1.15,clip_on=False)
fig.text(.012,ey(.74),"Not correct",ha="left",va="bottom",fontsize=7.5,color=INK,weight="bold")
fig.add_artist(Line2D([.012,.988],[ey(.60)]*2,color="#9a9a9a",lw=.6))
fig.add_artist(Line2D([.012,.988],[ey(eypos[-2]-.60)]*2,color="#bbbbbb",lw=.6))
fig.text(.012,ey(eypos[-1]+.80),"Follow-up, run after the main study closed",ha="left",va="center",fontsize=7,color=NOTE)
save(fig,"fig4_exit")

# ---- Appendix figure: full-arm passes on two serving stacks ----
FS=6
fig,ax=plt.subplots(figsize=(width,2.12))
fig.subplots_adjust(left=.03,right=.90,top=.975,bottom=.16)
stack=[]
for r,ss in [(Q,(series[0],series[2])),(M,(series[3],series[4])),(P,(None,series[5]))]:
    stack.append((r,[armrow(FS,s,arms[-1]) if s else None for s in ss]))
missing=value(FS,P+" BF16 all-views (not scored)",[("post_close_followup","formats","bf16","natural",arms[-1],"allviews")])
assert missing is None
stack.sort(key=lambda t:(t[1][0] is None,-(abs(t[1][1][0]-t[1][0][0]) if t[1][0] else 0)))  # largest change first, follow-up last
OFF=.15
def point(row,yy,c,name,style):
    v,_,lo,hi=row
    whisker(ax,v,lo,hi,yy,color=c,cap=0)
    kw=dict(hollow=dict(mfc="white",mec=c,mew=1.4),filled=dict(mfc=c,mec=c,mew=1.0),follow=dict(mfc=tint(c,.55),mec=c,mew=1.0))[style]
    ax.plot(v,yy,"o",ms=5.6,zorder=7,clip_on=False,**kw)
    if hi+34<n:
        ax.text(hi+4,yy,f"{name}  {v}",ha="left",va="center",fontsize=7.5,color=INK)
    else:
        ax.text(lo-4,yy,f"{name}  {v}",ha="right",va="center",fontsize=7.5,color=INK)
for j,(r,(bf,q4)) in enumerate(stack):
    yy=-j; c=colors[r]
    ax.add_patch(Rectangle((0,yy-.31),n,.62,facecolor="#f1f1f1",edgecolor="none",zorder=1))
    ax.text(0,yy+.47,r,ha="left",va="center",fontsize=7.5,color=INK,weight="bold")
    if bf:
        point(bf,yy+OFF,c,"BF16","hollow")
        point(q4,yy-OFF,c,"Q4","filled")
    else:
        ax.text(n,yy+.47,"follow-up, run after the main study closed",ha="right",va="center",fontsize=7,color=NOTE)
        notrun_text(ax,2,yy+OFF,"BF16 not run (never served)")   # no mark on the count axis
        point(q4,yy-OFF,c,"Q4","follow")
ax.set(xlim=(-3,n+3),ylim=(-len(stack)+.55,.64),xticks=[0,50,100,n],yticks=[])
ax.set_xlabel(f"Lineages passing all four views, full arm (of {n})",fontsize=7.5)
for sp in ("left","bottom"):
    ax.spines[sp].set_visible(False)
ax.tick_params(axis="x",length=0,pad=1)
save(fig,"fig6_stack")

(out/"fig_data.json").write_text(json.dumps({"input_sha256":sha,"records":records},ensure_ascii=False,indent=2)+"\n",encoding="utf8")
ledger=["# Figure number sources","", "RFC 6901 pointers refer to the frozen stats.json. Figure numbers are the printed numbers in the paper. Axes and style constants are not observations.","",
        "| Fig. | Quantity | Value | Operation | File | JSON pointers |","|---:|---|---:|---|---|---|"]
for a in records:
    ledger.append("| {} | {} | {} | {} | `{}` | {} |".format(a["figure"],a["label"],json.dumps(a["value"]),a["operation"],a["source"],"; ".join("`"+p+"`" for p in a["pointers"])))
(out/"NUMBER_SOURCES.md").write_text("\n".join(ledger)+"\n",encoding="utf8")
def fmt(v):
    return f"{v:.8f}".rstrip("0").rstrip(".")
def latexrow(cells):
    return " & ".join(map(str,cells))+r" \\"
t=[r"\begin{table*}[!ht]\centering\small",r"\begin{tabular}{lrrrrrr}\toprule",
   latexrow(["Arm","Q3 BF/off","Q3 BF/on","Q3 Q4/off","Min. BF/off","Min. Q4/off","Q3.5 Q4/off"]),r"\midrule"]
for arm in arms:
    cells=[r"\texttt{"+code(arm)+"}"]
    for s in series:
        if rows[s,arm] is None:
            cells.append("---")
            continue
        y,_,lo,hi=rows[s,arm]
        cells.append(f"{y} [{fmt(lo)}, {fmt(hi)}]")
    t.append(latexrow(cells))
t.extend([r"\bottomrule\end{tabular}",r"\caption{\figureExactCaption{} Denominator: "+str(n)+". Rules: "+"; ".join(f"{label.lower()} {y} [{fmt(b[0])}, {fmt(b[1])}]" for label,y,b in rules)+r".}\label{tab:figure-arm-intervals}\end{table*}"])
(texdir/"figure-exact.tex").write_text("\n".join(t)+"\n",encoding="utf8")
