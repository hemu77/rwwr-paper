"""Standalone journal figure for the CyVerse notebook. Input is the verified primary summary."""
import json,sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
o=Path(sys.argv[1]); s=json.loads((o/"summary.json").read_text());assert s["complete"]
assert json.loads((o/"independent-recount.json").read_text())["identical_bundle_score"]
data=s["metrics"];order=["full","bm25","links","qwen_rank","ptr17","ptr29","ptr43","oracle"]
names=["Stock Qwen · all six","BM25","Identifier + BM25","Stock Qwen selector","Pointer · seed 17","Pointer · seed 29","Pointer · seed 43","Gold evidence + filler"]
fig,ax=plt.subplots(figsize=(9.6,5.3));fig.subplots_adjust(left=.29,right=.80,top=.79,bottom=.17)
for y,a in enumerate(order):
    counts=data[a];e=counts["recall"][0]; ok=counts["strict"]
    assert 0<=ok<=e<=128
    ax.plot([ok,e],[y,y],color="#a5afb9",lw=1.4,zorder=1)
    ax.scatter(e,y,marker="D",facecolors="white",edgecolors="#70561a",s=44,zorder=3)
    ax.scatter(ok,y,marker="o",color="#174768",s=46,zorder=4)
    ax.text(132,y,f"{ok:3d}   /   {e:3d}",va="center",fontfamily="monospace",fontsize=10,clip_on=False)
ax.set(yticks=range(len(names)),yticklabels=names,xlim=(-1,129),xticks=[0,32,64,96,128],xlabel="Questions (out of 128)");ax.invert_yaxis()
ax.set_axisbelow(True);ax.grid(axis="x",color="#dedfe0",lw=.7);ax.spines[["left","right","top"]].set_visible(False)
ax.tick_params(axis="y",length=0,pad=10);ax.scatter([],[],color="#174768",label="Supported final decision");ax.scatter([],[],marker="D",facecolors="white",edgecolors="#70561a",label="Required evidence shown")
fig.legend(*ax.get_legend_handles_labels(),loc="upper left",bbox_to_anchor=(.05,.90),frameon=False,ncol=2,fontsize=10)
fig.text(.06,.948,"Finding the passage vs. using it correctly",fontsize=19,weight="bold",color="#22303b")
fig.text(.06,.042,"32 four-version bundles · 8 synthetic layouts · unchanged Qwen3-4B Q4_K_M · model decisions, not desktop executions",fontsize=9,color="#3d4851")
assert not (o/"evidence-vs-answer.png").exists()
fig.savefig(o/"evidence-vs-answer.png",dpi=160,facecolor="white");plt.close(fig)
