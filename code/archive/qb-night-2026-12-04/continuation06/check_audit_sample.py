"""Verify the final private audit pack against the staged raw predictions, not the paper."""
from collections import defaultdict
from hashlib import sha256
import json, re, sys
from pathlib import Path

def certify(stage, audit):
    j=lambda p:json.loads(p.read_bytes())
    g={}
    for f in ("natural","external","exit"):
        for x in j(stage/"labels"/(f+".json")):
            assert x["id"] not in g
            g[x["id"]]=(x.get("dataset",f),x.get("gold",x.get("answer")))
    raw=defaultdict(dict);sample=j(audit)
    counts={"natural":4256,"ConflictBank":1200,"FaithEval":1200,"exit":48}
    for f in sorted((stage/"raw").glob("*.jsonl")):
        m=re.fullmatch(r"(qwen3-4b|qwen35-4b|ministral3-3b-instruct)-(?:natural-)?(bf16|q4)-(off|on)\.jsonl",f.name)
        assert m
        for line in f.read_bytes().splitlines():
            if not line:continue
            row=json.loads(line);i=row["id"];pop,reference=g[i];k=(i,row["arm"]);s="/".join((*m.groups(),pop))
            assert k not in raw[s]
            raw[s][k]=(reference,row["reply"]["raw"],row["reply"]["stop"],row["logical_sha256"],row["wire_sha256"])
    assert set(sample["strata"])==set(raw)
    assert sample["observed_replies"]==sum(map(len,raw.values()))
    for name in ("registered","partial_supplement"):
        actual=defaultdict(set)
        for r in sample[name]:
            s="/".join(r[k] for k in ("model","format","thinking","population"));k=(r["id"],r["arm"])
            assert k not in actual[s] and raw[s][k]==tuple(r[t] for t in ("reference","raw","stop","logical_sha256","wire_sha256"))
            actual[s].add(k)
        for s,rows in raw.items():
            n=len(rows);cap=counts[s.split("/")[-1]];assert n<=cap
            required=(n+9)//10 if (name=="registered")== (n==cap) else 0
            assert sample["strata"][s]["observed"]==n and sample["strata"][s]["expected"]==cap
            rank=lambda k:sha256(("qbnight-output-audit-412|"+"|".join(k)).encode()).digest()
            assert actual[s]==set(sorted(rows,key=rank)[:required]),s
        assert len(sample[name])==sum(map(len,actual.values()))
    assert len(sample["registered"])==sample["registered_n"] and len(sample["partial_supplement"])==sample["supplemental_n"]
    assert sample["sample_n"]==sample["registered_n"]+sample["supplemental_n"]
    print("Verified",sample["sample_n"],"selected raw outputs and references in",len(raw),"observed strata; registered",sample["registered_n"],"partial supplement",sample["supplemental_n"])
if __name__=="__main__":certify(Path(sys.argv[1]),Path(sys.argv[2]))
