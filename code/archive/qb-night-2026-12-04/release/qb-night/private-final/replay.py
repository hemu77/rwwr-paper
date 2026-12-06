"""Independent aggregate readback in the exported package. Standard library, no model/network."""
import collections,hashlib,json,re,sys
from pathlib import Path
def verify(p):
    p=p.resolve(strict=True)
    for line in (p/"MANIFEST.sha256").read_text(encoding="utf8").splitlines():
        digest,name=line.split("  ",1);f=(p/name).resolve(strict=True)
        if not f.is_relative_to(p) or hashlib.sha256(f.read_bytes()).hexdigest()!=digest:raise ValueError("manifest mismatch")
    sys.path.insert(0,str(p/"scoring"))
    from score_exact import score,unique
    d=lambda n:json.loads((p/n).read_bytes())
    byid=lambda n:{v["id"]:v for v in d(n)}
    exp=d("stats.json");natural=byid("labels/natural.json");views=byid("views/natural.json");external=byid("labels/external.json");exits=byid("labels/exit.json")
    seen=set();values=collections.defaultdict(dict);audit=[]
    for f in sorted((p/"raw").glob("*.jsonl")):
        m=re.fullmatch(r"(qwen3-4b|qwen35-4b|ministral3-3b-instruct)-(natural-)?(q4|bf16)-(off|on)\.jsonl",f.name)
        if not m:raise ValueError("unrecognized prediction file")
        fam,nat,fmt,mode=m.groups();base="/".join((fam,fmt,mode))
        for line in f.read_bytes().splitlines():
            if not line:continue
            x=json.loads(line);i=x["id"];arm=x["arm"];key=(base,i,arm)
            if key in seen:raise ValueError("duplicate prediction")
            seen.add(key);r=x["reply"];raw=r["raw"];stop=r["stop"]
            if nat:
                v=natural[i];source={z["status"]:z["text"] for z in views[i]["records"]}
                ok=score(raw,stop,source["current"],source["archived"],v["gold"])["exact"]
                values[base,"natural",arm][i]=ok;continue
            n=exits[i] if i in exits else external[i];gold=n.get("gold",n.get("answer"))
            try:parsed=json.loads(raw,object_pairs_hook=unique)
            except (ValueError,TypeError):parsed=None
            valid=stop in ("stop","eos") and isinstance(parsed,dict) and set(parsed)=={"answer"} and isinstance(parsed["answer"],str) and parsed["answer"].strip()
            if valid and isinstance(gold,list):
                ans=[a.strip() for a in parsed["answer"].split(" | ")];ok=len(set(ans))==len(ans)==len(gold) and set(ans)==set(gold)
            else:ok=bool(valid and parsed["answer"]==gold)
            values[base,"exit" if i in exits else n["dataset"],arm][i]=ok
    assert len(seen)==exp["total_unique_replies"]
    for base,arms in exp["natural"].items():
        for arm,cell in arms.items():
            obs=values[base,"natural",arm];assert len(obs)==cell["observed"]
            if len(obs)!=len(natural):assert cell["allviews"] is None;continue
            families=collections.defaultdict(dict)
            for i,ok in obs.items():families[natural[i]["lineage"]][natural[i]["view"]]=ok
            assert all(len(v)==4 for v in families.values())
            assert sum(all(v.values()) for v in families.values())==cell["allviews"]["correct"]
            for v in ("control","current","obsolete","remove"):
                assert sum(rs[v] for rs in families.values())==cell["per_view"][v]["correct"]
        for ds,arms in exp["external"][base].items():
            for arm,c in arms.items():
                obs=values[base,ds,arm];assert len(obs)==c["observed"]
                if c["exact"] is not None:assert sum(obs.values())==c["exact"]["correct"] and len(obs)==c["expected"]
        for sg,c in exp["exit"][base].items():
            obs=[ok for i,ok in values[base,"exit","host_exit_packet"].items() if exits[i]["historical_group"]==sg]
            assert len(obs)==c["observed"]
            if c["correct"] is not None:assert sum(obs)==c["correct"] and len(obs)==c["expected"]
    print("Independent packaged replay:",len(seen),"unique predictions; every measured reader numerator and denominator agrees.")
if __name__=="__main__":verify(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parent)
