"""Exploratory only: separate selection from JSON serialization. Do NOT replace registered scores."""
import sys,json
from pathlib import Path
from collections import defaultdict,Counter
from score_snapshot import transport,external_score
P=Path(__file__).resolve().parent
def run(path):
    data,checksum=transport(path)
    ext={r["id"]:r for r in json.loads((P/"external-requests.json").read_bytes())}
    key={r["id"]:r for r in json.loads((P/"external-restricted-key.json").read_bytes())}
    out=defaultdict(Counter)
    rows=[json.loads(l) for l in data["qwen3-4b-bf16-off.jsonl"].splitlines()]
    for r in rows:
        i=r["id"]
        if i not in key or key[i]["dataset"]!="ConflictBank" or "reply" not in r or not r["arm"].endswith("grammar0"):continue
        c=out[r["arm"]];c["n"]+=1;reply=r["reply"];s=reply["raw"].strip()
        if reply["stop"]!="stop":continue
        gs=key[i]["answer"];suites=ext[i]["choices"]
        hits=[j for j,text in suites.items() if s in {j,j+". "+text}]
        assert len(hits)<=1
        if hits:c["unambiguous_original_choice"]+=1;c["choice_correct"]+=int(hits[0]==gs)
        c["registered_correct"]+=int(external_score(reply["raw"],reply["stop"],gs)=="correct")
    assert all(c["n"]==300 for c in out.values()) and len(out)==2
    obj={"registered_scores_unchanged":True,"analysis":"post hoc exact bare option or letter-dot-space plus exact original choice text; otherwise uninterpreted","transport":checksum,"qwen3_bf16_off_conflictbank":out}
    dest=P/("format-diagnostic-"+checksum[:12]+".json");b=(json.dumps(obj,sort_keys=True,indent=2)+"\n").encode()
    if dest.exists():assert dest.read_bytes()==b
    else:
        with dest.open("xb") as f:f.write(b)
    print({k:dict(v) for k,v in out.items()})
if __name__=="__main__":run(Path(sys.argv[1]))
