"""Post-freeze sensitivity: hold out each writing layout; paired cluster sign flip."""
from itertools import product
import json,sys
from pathlib import Path
from blind_author import AUTHORS
o=Path(sys.argv[1]);get=lambda n:json.loads((o/n).read_text())
rows=[json.loads(x) for x in (o/"rows.jsonl").read_text().splitlines()]
cases=get("heldout.json");base=get("summary.json")["best"];pairs={}
flags={(r["case"],r["arm"]):r["strict"] for r in rows}
for family,fn in AUTHORS:
    queries={fn(w,"intact")[0] for w in range(4)}
    buckets={c["bundle"] for c in cases if c["query"] in queries}
    assert len(buckets)==4
    def correct(a,b):return all(flags[c["id"],a] for c in cases if c["bundle"]==b)
    pairs[fn.__name__]=sum(int(correct("ptr17",b))-int(correct(base,b)) for b in buckets)
assert len(pairs)==8
obs=sum(pairs.values());null=[sum(v*sign for v,sign in zip(pairs.values(),signs)) for signs in product((-1,1),repeat=8)]
result=dict(base=base,net_wins_by_layout=pairs,remove_one_layout_delta_pp={layout:round(100*(obs-v)/28,3) for layout,v in pairs.items()},
    sign_flip_two_sided=sum(abs(n)>=abs(obs) for n in null)/len(null),
    note="Sensitivity only. Eight writing layouts, not 128 independent texts. Conditional on exchangeability; baseline selected on this pilot; not a confirmatory publication p-value.")
with (o/"layout-sensitivity.json").open("x") as f:json.dump(result,f,indent=2)
print("LAYOUT",json.dumps(result),flush=True)
