"""Independently recount the exported CyVerse JSON. No model, network, or writes."""
import argparse
import hashlib
import json
import math
import statistics
from collections import Counter
from pathlib import Path

from study import ARMS, SHA, VIEWS, payload, rule, test


def verify(path):
    bundle=json.loads(path.read_text(encoding="utf8"))
    files=bundle["files"]
    assert set(files)==set(bundle["sha256"])
    for k,v in files.items():assert hashlib.sha256(v.encode()).hexdigest()==bundle["sha256"][k],k
    base=Path(__file__).resolve().parent
    for n in ("study.py","PROTOCOL.md"):
        assert (base/n).read_text(encoding="utf8")==files[n],f"changed local {n}"
    freeze=json.loads(files["freeze.json"])
    assert all(freeze[k]==bundle["sha256"][n] for k,n in [("study","study.py"),("cases","cases.json")])
    d=json.loads(files["runtime.json"])
    assert d["model_sha"]==SHA and d["resident"][0]["size_vram"]>0
    cases=json.loads(files["cases.json"]);assert cases==test()
    answers={}
    for row in map(json.loads,files["rows.jsonl"].splitlines()):
        k=(row["id"],row["arm"]);assert k not in answers;answers[k]=row
    assert set(answers)=={(c["id"],a) for c in cases for a in ["overlap"]+ARMS}
    score=json.loads(files["scores.json"])
    for arm in ["overlap"]+ARMS:
        for c in cases:
            row=answers[c["id"],arm]
            if arm=="overlap":assert row["answer"]==rule(c);continue
            body=payload(c,arm)
            assert hashlib.sha256(json.dumps(body,sort_keys=True).encode()).hexdigest()==row["request_sha"]
            try:a=json.loads(row["raw"].strip())
            except ValueError:a=None
            assert row["answer"]==(a if a in body["format"]["enum"] else "INVALID")
        def exact(c):return answers[c["id"],arm]["answer"]==c["gold"]
        counts={v:sum(exact(c) for c in cases if c["view"]==v) for v in VIEWS}
        families=[all(exact(c) for c in cases if c["family"]==i) for i in range(12)]
        assert counts==score[arm]["by_view"] and sum(families)==score[arm]["all_family"]
        assert sum(counts[v] for v in VIEWS[:3])==score[arm]["supported"]
        assert counts["conflict"]==score[arm]["conflict"] and counts["removed"]==score[arm]["removed"]
        subset=cases[10:]
        print(arm,counts,"all-ten",sum(families),"/12; excluding badge:",
              sum(families[1:]),"/11 families,",sum(exact(c) for c in subset if c["gold"]!="UNKNOWN"),"/66 supported,",
              sum(exact(c) for c in subset if c["view"]=="removed"),"/22 removed,",
              sum(exact(c) for c in subset if c["view"]=="conflict"),"/22 conflict")
        if arm in ARMS:
            ms=sorted(answers[c["id"],arm]["ms"] for c in cases)
            assert round(statistics.median(ms),1)==score[arm]["median_ms"]
            assert round(ms[math.ceil(.95*len(ms))-1],1)==score[arm]["p95_ms"]
            print("median/p95 ms",score[arm]["median_ms"],score[arm]["p95_ms"])
    for v in VIEWS:
        cnt=Counter()
        for c in cases:
            if c["view"]!=v:continue
            a,b=[answers[c["id"],arm]["answer"]==c["gold"] for arm in ARMS]
            cnt[["both_wrong","gain","loss","both_right"][int(a)*2+int(b)]]+=1
        assert dict(cnt)==score["paired"][v]
    print("GPU:",d["gpu"],"; resident bytes:",d["resident"][0]["size_vram"])
    print("Rows:",len(answers),"bundle SHA-256:",hashlib.sha256(path.read_bytes()).hexdigest())


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("bundle",type=Path);verify(p.parse_args().bundle)
