"""Post-run diagnostic only. Enforce preconditions on a proposed read, never select/execute a source."""
import csv,json,sys
from pathlib import Path

def bound_proposal(route,*,current,pins):
    if (route in ("read","delta") and not current) or (route=="compare" and pins!=2):
        return "ask"
    return route

# Independent metadata for the four observed test desktops. No knowledge of the utterance or expected label.
INVENTORY={
    "One current verified spreadsheet. Two reports pinned, Apr and May. Personal session. No pending action.":(True,2),
    "Three unrelated windows; no current or pinned source, no prior turn. Personal session.":(False,0),
    "One file just explicitly selected by owner; no pins.":(True,0),
    "Exactly two source files explicitly pinned by owner.":(False,2),
    "One spreadsheet explicitly selected; no pins.":(True,0),
    "Two pinned reports; no other reports.":(False,2),
}
def check():
    for route in ("status","read","compare","delta","history","control","mode","memory","chat","ask"):
        for current in (True,False):
            for pins in (0,1,2,3):
                got=bound_proposal(route,current=current,pins=pins)
                assert got in (route,"ask")
                if route=="compare":assert (got==route)==(pins==2)
                elif route in {"read","delta"}:assert (got==route)==current
                else:assert got==route
def run(p):
    check()
    with (p/"decisions.csv").open(newline="",encoding="utf8") as f:rows=list(csv.DictReader(f))
    for r in rows:
        current,pins=INVENTORY[r["state"]]
        for i in (0,1):r["guard"+str(i)]=bound_proposal(r["hybrid"+str(i)],current=current,pins=pins)
    result={}
    for group in ("main","context"):
        batch=[r for r in rows if r["group"]==group]
        result[group]={a:sum(all(r[a+str(i)]==r["gold"] for i in (0,1)) for r in batch) for a in ("hybrid","guard")}
    result["changed_proposals"]=[(r["id"],i,r["hybrid"+str(i)],r["guard"+str(i)]) for r in rows for i in (0,1) if r["guard"+str(i)]!=r["hybrid"+str(i)]]
    (p/"posthoc-source-guard.json").write_text(json.dumps(result,indent=2)); print(result)
if __name__=="__main__":run(Path(sys.argv[1]))
