"""Create the two data-free diagrams at their final publication widths.

Both read left to right. Grey is the host (no model); the reader (a language model) is a white box with an
ink outline, so that no reader hue from the data figures is reused for the generic reader.
Values in the lineage diagram are placeholders, not data.
"""
from pathlib import Path
import matplotlib as mpl
mpl.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.patches import FancyBboxPatch

OUT = Path(__file__).resolve().parent
mpl.rcParams.update({"pdf.fonttype": 42, "font.family": "Liberation Sans",
                     "text.color": "#1a1a1a", "savefig.facecolor": "white"})
INK, MUTE, LINE = "#1a1a1a", "#6b6b6b", "#8a8a8a"
HOST_BG, HOST_EDGE = "#ececec", "#7a7a7a"
READ_BG, READ_EDGE, READ_INK = "white", "#3a3a3a", "#1a1a1a"
HI_BG, HI_EDGE = "#fff2b3", "#8a7a2a"      # the one highlight: what changed

def canvas(w, h):
    fig = plt.figure(figsize=(w, h))
    ax = fig.add_axes((0, 0, 1, 1), xlim=(0, w*72), ylim=(h*72, 0))
    ax.axis("off")
    return fig, ax

def text(ax, x, y, s, size=7.5, ha="left", **kw):
    return ax.text(x, y, s, fontsize=size, ha=ha, va="center", **kw)

def box(ax, x, y, w, h, bg="white", edge=LINE, lw=.8, ls="-", r=3):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}",
                                linewidth=lw, edgecolor=edge, facecolor=bg, linestyle=ls))

def arrow(ax, x, y, x2, y2=None, color=INK, lw=.9):
    ax.annotate("", xy=(x2, y if y2 is None else y2), xytext=(x, y),
                arrowprops=dict(arrowstyle="-|>", color=color, lw=lw, shrinkA=0, shrinkB=0, mutation_scale=11))

def save(fig, name):
    for d in (OUT, OUT.parent/"rwwr-december"):
        fig.savefig(d/(name+".pdf"), metadata={"Creator": "Matplotlib", "CreationDate": None, "ModDate": None})
    plt.close(fig)

def lineage():
    f, a = canvas(3.03, 1.88)
    XC, XA, XT, CW, CH = 70, 116, 172, 43, 13     # chip columns: current, archived | expected answer
    XD = (XA+CW+XT)/2                              # divider between the inputs and the result
    for x, s, w in [(XC, "Current\nrecord", "normal"), (XA, "Archived\nrecord", "normal"), (XT, "Expected\nanswer", "bold")]:
        a.text(x+CW/2, 13, s, fontsize=7.5, ha="center", va="center", weight=w, linespacing=1.1)
    text(a, 3, 13, "View", 7.5)
    a.plot([3, 215], [25.5, 25.5], color=LINE, lw=.6)
    a.plot([XD, XD], [3, 112], color=LINE, lw=.6)
    def chip(x, y, s, kind="plain", out=False):
        # "hi" = differs from Original. "gone" also differs: the support was removed on purpose (a constructed,
        # measured condition), so it is solid. Dashed outlines are kept for unmeasured cells in the data figures.
        bg, edge = {"plain": ("white", LINE), "hi": (HI_BG, HI_EDGE), "gone": (HI_BG, HI_EDGE)}[kind]
        if out:
            edge = INK
        box(a, x, y-CH/2, CW, CH, bg, edge, 1.1 if out else (1.0 if kind != "plain" else .7))
        a.text(x+CW/2, y, s, fontsize=7.2, ha="center", va="center", weight="bold" if out else "normal",
               style="italic" if kind == "gone" else "normal", color=INK)
    rows = [("Original", ("new", "plain"), ("old", "plain"), ("new", "plain")),
            ("Current changed", ("newer", "hi"), ("old", "plain"), ("newer", "hi")),
            ("Archive changed", ("new", "plain"), ("older", "hi"), ("new", "plain")),
            ("Support removed", ("removed", "gone"), ("old", "plain"), ("UNKNOWN", "hi"))]
    for i, (view, c, b, t) in enumerate(rows):
        y = 40 + 21*i
        text(a, 3, y, view, 7.5)
        chip(XC, y, *c); chip(XA, y, *b)
        chip(XT, y, *t, out=True)
    a.plot([3, 215], [116, 116], color=LINE, lw=.6)
    box(a, 4, 122.5, 12, 9, HI_BG, HI_EDGE, 1.0, r=2)
    text(a, 20, 127, "changed from Original.  Values are placeholders.", 7.2)
    save(f, "fig1")

def architecture():
    f, a = canvas(6.30, 3.12)
    XI, WI = 4, 92          # input
    XP, WP = 114, 226        # the two paths
    XS, WS = 358, 92         # score
    def head(y, tag, title):
        box(a, 4, y-7, 14, 14, INK, INK, r=2)
        text(a, 11, y, tag, 8.5, ha="center", weight="bold", color="white")
        text(a, 24, y, title, 9.5, weight="bold")
    def node(x, y, w, h, title, lines, kind="plain", sub=""):
        bg, edge, fg = {"plain": ("white", LINE, INK), "host": (HOST_BG, HOST_EDGE, INK),
                        "reader": (READ_BG, READ_EDGE, READ_INK)}[kind]
        box(a, x, y, w, h, bg, edge, 1.2 if kind == "reader" else .8)
        t = text(a, x+7, y+11, title, 8.5, weight="bold", color=fg)
        if sub:
            a.annotate(sub, xy=(1, 0), xycoords=t, xytext=(5, 0), textcoords="offset points",
                       fontsize=7.2, va="bottom", color=MUTE)
        for i, line in enumerate(lines):
            text(a, x+7, y+23.5+i*9.8, line, 7.5)
    def lane(y0, tag, title, inp, host, reader, score, hh, hr):
        head(y0+8, tag, title)
        yh, yr = y0+20, y0+20+hh+5
        ymid = (yh+yr+hr)/2
        node(XI, ymid-26, WI, 52, *inp)
        node(XP, yh, WP, hh, *host, kind="host", sub="no model")
        node(XP, yr, WP, hr, *reader, kind="reader", sub="small language model")
        node(XS, ymid-26, WS, 52, *score)
        xm = (XI+WI+XP)/2
        a.plot([XI+WI, xm], [ymid, ymid], color=INK, lw=.9)
        a.plot([xm, xm], [yh+hh/2, yr+hr/2], color=INK, lw=.9)
        arrow(a, xm, yh+hh/2, XP); arrow(a, xm, yr+hr/2, XP)
        xn = (XP+WP+XS)/2
        a.plot([XP+WP, xn], [yh+hh/2, yh+hh/2], color=INK, lw=.9)
        a.plot([XP+WP, xn], [yr+hr/2, yr+hr/2], color=INK, lw=.9)
        a.plot([xn, xn], [yh+hh/2, yr+hr/2], color=INK, lw=.9)
        arrow(a, xn, ymid, XS)
        return yr+hr
    end = lane(0, "A", "Revision task",
               ("One view", ["question", "current record", "archived record"]),
               ("Host rule", ["Never reads the question. Returns the first current-record",
                              "quantity absent from the archive, else UNKNOWN."]),
               ("Reader", ["Reads the question and current record, plus the archived record",
                           "unless the host filter hides it. Instruction and grammar vary."]),
               ("Exact match", ["scored per view;", "a lineage passes only", "if all 4 are correct"]), 39, 39)
    a.plot([4, 450], [end+7, end+7], color="#cfcfcf", lw=.6)
    lane(end+12, "B", "Exit task",
         ("One attempt", ["requested invocation", "receipt log"]),
         ("Host lookup", ["Uses only the receipt of the requested attempt.",
                          "exit 0: YES    nonzero: NO    missing or conflicting: UNKNOWN"]),
         ("Reader", ["Reads the same recorded attempts as text;",
                     "answers YES, NO or UNKNOWN."]),
         ("Verdict match", ["scored per attempt:", "16 original,", "32 retry or missing"]), 39, 39)
    save(f, "architecture")

if __name__ == "__main__":
    lineage()
    architecture()
