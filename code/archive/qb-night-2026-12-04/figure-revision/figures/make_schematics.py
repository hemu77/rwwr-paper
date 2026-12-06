"""Create the two data-free diagrams at their final publication widths."""
from pathlib import Path
import matplotlib as mpl
mpl.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.patches import Rectangle

OUT = Path(__file__).resolve().parent
mpl.rcParams.update({"pdf.fonttype": 42, "font.family": "DejaVu Sans",
                     "text.color": "#202731", "savefig.facecolor": "white"})
INK, GRAY, TEAL, PALE = "#202731", "#495560", "#145951", "#eef5f3"

def canvas(w, h):
    fig = plt.figure(figsize=(w, h))
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0,w*72), ylim=(h*72,0))
    ax.axis("off")
    return fig, ax

def label(ax,x,y,s,size=8,**kw):
    return ax.text(x,y,s,fontsize=size,ha="left",va="center",**kw)

def rule(ax,x,y,x2,color="#c5ccd0",lw=.6):
    ax.plot([x,x2],[y,y],color=color,lw=lw,solid_capstyle="butt")

def band(ax,x,y,w,h,fill):
    ax.add_patch(Rectangle((x,y),w,h,facecolor=fill,edgecolor="none"))

def save(fig,name):
    fig.savefig(OUT/(name+".pdf"), metadata={"Creator":"Matplotlib","CreationDate":None,"ModDate":None})
    plt.close(fig)

def lineage():
    f,a=canvas(3.03,2.35)
    label(a,4,8,"One question, four views",11,weight="bold")
    label(a,4,22,"Letters denote distinct value spans.",8,color=GRAY)
    for x,s in [(4,"View"),(92,"Current"),(136,"Archive"),(182,"Target")]:
        label(a,x,40,s,7.5,weight="bold")
    rule(a,4,47,214,GRAY)
    for i,(view,c,b,t) in enumerate([("Original","A","B","A"),("Current changed","C","B","C"),
                                     ("Archive changed","A","D","A"),("Support removed","—","B","UNKNOWN")]):
        y=57+16*i
        if i%2==1: band(a,4,y-7.5,210,15,"#f2f4f4")
        label(a,5,y,view,7.7)
        for x,s in [(100,c),(145,b)]: label(a,x,y,s,8)
        a.text(213,y,t,ha="right",va="center",fontsize=7.1 if t=="UNKNOWN" else 8,weight="bold")
    rule(a,4,114,214,GRAY)
    label(a,4,128,"Host rule",8,weight="bold");label(a,58,128,"Both records; no question.",8)
    label(a,4,144,"Reader",8,weight="bold");label(a,58,144,"Question and both records,",8)
    label(a,58,156,"or current only if filtered.",8)
    save(f,"fig1")

def architecture():
    from matplotlib.patches import FancyBboxPatch
    f,a=canvas(6.30,3.92)
    def head(y,tag,title):
        band(a,4,y,16,16,INK)
        label(a,8.4,y+8,tag,8.8,weight="bold",color="white")
        label(a,27,y+8,title,11.5,weight="bold")
    def node(x,y,w,h,title,lines,kind="neutral"):
        bg,edge,fg={"neutral":("white","#a8b3b5",INK),
                    "host":("#f1f3f3","#819095",INK),
                    "reader":(PALE,"#629790",TEAL),
                    "score":("#e7ecec","#88999b",INK)}[kind]
        a.add_patch(FancyBboxPatch((x,y),w,h,boxstyle="round,pad=0,rounding_size=3",
                                  linewidth=.7,edgecolor=edge,facecolor=bg))
        label(a,x+6,y+11,title,8.8,weight="bold",color=fg)
        for i,line in enumerate(lines):label(a,x+6,y+25+i*10.5,line,7.9)
    def wire(*pts):
        xs,ys=zip(*pts)
        a.plot(xs,ys,color=GRAY,lw=.95,solid_capstyle="butt")
    def arrow(x,y,x2):
        a.annotate("",xy=(x2,y),xytext=(x,y),
                   arrowprops=dict(arrowstyle="-|>",color=GRAY,lw=.95,shrinkA=0,shrinkB=0,mutation_scale=8))
    head(3,"A","Document revisions")
    node(4,64,84,54,"Lineage view",["Question, current","and archive"])
    wire((88,91),(99,91));wire((99,53),(99,129))
    arrow(99,53,111);arrow(99,129,111)
    node(112,28,108,50,"Host rule",["Scan current quantities.","Ignore the question."],"host")
    arrow(220,53,234)
    node(235,28,110,50,"Rule answer",["First absent from archive,","else UNKNOWN."],"host")
    node(112,99,108,60,"Visibility filter",["Question + current;","include archive only","when filter is off."],"reader")
    arrow(220,129,234)
    node(235,99,110,60,"Reader answer",["General or quote-or-","UNKNOWN instruction;","JSON grammar on/off."],"reader")
    wire((345,53),(355,53),(355,129),(345,129));arrow(355,91,365)
    node(366,58,83,66,"Exact match",["Score each path","against the span","or UNKNOWN","for a removal."],"score")
    rule(a,4,173,449)
    head(182,"B","Recorded process exits")
    node(4,216,105,53,"Recorded input",["Requested invocation","and receipt log"])
    arrow(109,242,126)
    node(127,211,141,63,"Match terminal evidence",["Use only the named attempt.","Never substitute a retry or","infer an action’s effects."],"host")
    arrow(268,242,286)
    node(287,211,162,63,"Process-exit verdict",["Missing or conflicting: UNKNOWN","Otherwise, zero exit code: YES","Otherwise, nonzero exit code: NO"],"score")
    save(f,"architecture")

if __name__=="__main__":
    lineage()
    architecture()
