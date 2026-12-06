"""Render public-facing table bodies from scored receipts; never render raw texts or case IDs."""
import argparse,json,pathlib
from itertools import product
IDS=("qwen3-4b","qwen35-4b","ministral3-3b-instruct")
NAMES=("Qwen3-4B","Qwen3.5-4B","Ministral 3 3B")
DASH=r"\textemdash{}"
END=r" \\"
def tab(xs):return " & ".join(xs)+END
def natural_cell(x):
    if x["allviews"] is None:return DASH
    a=x["allviews"];assert x["observed"]==x["expected"]==532 and a["n"]==133
    return str(a["correct"])+r" {\scriptsize ["+", ".join(f"{v*100:.1f}" for v in a["ci95"])+"]}"
def generate(s):
    nat=[]; ext=[];exits=[]
    for f,p,g in product(range(2),repeat=3):
        arm=f"f{f}p{p}g{g}"
        nat.append(tab([str(f),str(p),str(g)]+[natural_cell(s["natural"][m+"/bf16/off"][arm]) for m in IDS]))
    for dataset in ("ConflictBank","FaithEval"):
        for m,name in zip(IDS,NAMES):
            pop=s["external"][m+"/bf16/off"][dataset]
            def cell(a):
                if a["exact"] is None:return DASH
                t=a["exact"];assert t["n"]==a["expected"]==300 and a["observed"]==300
                return str(t["correct"])+r" {\scriptsize ["+", ".join(f"{v*100:.1f}" for v in t["ci95"])+"]}"
            ext.append(tab([dataset,name]+[cell(pop[f"ground{z}-grammar{q}"]) for z,q in product(range(2),repeat=2)]))
        if dataset=="ConflictBank":ext.append(r"\midrule")
    host=s["host_exit"]["groups"]
    exits.append(tab(["Host read path",str(host["frozen"]["correct"]),str(host["fresh"]["correct"])]))
    for m,name in zip(IDS,NAMES):
        v=s["exit"][m+"/bf16/off"]
        exits.append(tab([name]+[str(v[k]["correct"]) if v[k]["correct"] is not None else DASH for k in ("frozen","fresh")]))
    return {"natural-rows.tex":nat,"external-rows.tex":ext,"exit-rows.tex":exits}
def main():
    ap=argparse.ArgumentParser();ap.add_argument("stats",type=pathlib.Path);ap.add_argument("out",type=pathlib.Path);args=ap.parse_args()
    s=json.loads(args.stats.read_bytes());args.out.mkdir(parents=True,exist_ok=True)
    for name,lines in generate(s).items():
        body=("% Generated from verified receipts; no imputation.\n"+"\n".join(lines)+"\n").encode()
        p=args.out/name
        if p.exists():
            if p.read_bytes()!=body:raise ValueError("different table exists; choose versioned output: "+str(p))
        else:
            with p.open("xb") as f:f.write(body)
if __name__=="__main__":main()
