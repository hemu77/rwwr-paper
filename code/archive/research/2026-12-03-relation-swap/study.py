"""CyVerse stock-Qwen relation study. Run standalone; no EDITH imports or credentials."""
import argparse
import hashlib
import json
import os
import random
import re
import shutil
import socket
import statistics
import subprocess
import tempfile
import time
import urllib.request
from collections import Counter
from pathlib import Path

SHA = "ab27b9bfa375a178d6cba48f3ad892b94b7739659dcc7aae8058ce0ffed6b328"
REV = "2f3b082b1356a6123f7ed71e65aea340da25d53c"
MODEL = "edith-relation-q4"
SEED = 12032026
# Query, supporting clause, tempting but different relation. Literals are fictional.
FAMILIES = [
    ("Where do visitors pick up a badge?", "Visitor credentials are issued at", "Visitor badges are surrendered at"),
    ("Where should a loan laptop be returned?", "Check used loaner computers back in at", "Borrowers collect a loan laptop at"),
    ("Where is the approved drawing filed?", "Signed-off plans are archived at", "Draft drawings go for approval at"),
    ("Where do staff submit travel claims?", "Send a new trip reimbursement request to", "Collect a travel claim decision at"),
    ("Where is a repaired radio collected?", "Service-complete handsets are released at", "Take a radio that needs repair to"),
    ("Where do I report lost keys?", "Notify the missing-key desk at", "Claim found keys at"),
    ("Where is a replacement pass issued?", "New credentials for a lost pass are supplied at", "Report a pass needing replacement at"),
    ("Where should outgoing samples be delivered?", "Consign specimens for dispatch at", "Receive incoming samples at"),
    ("Where do I request a parking permit?", "File an application for parking authorization at", "Pick up a printed parking permit at"),
    ("Where are inspected parts stored?", "Components that passed inspection are kept at", "Bring parts awaiting inspection to"),
    ("Where do I cancel a reservation?", "Withdraw an existing booking at", "Make a new reservation at"),
    ("Where is the completed invoice paid?", "Settle a finalized bill at", "Submit an invoice for review at"),
]
PLACES = ["Cedar", "Juniper", "Willow", "Elm", "Linden", "Spruce", "Alder", "Birch"]
VIEWS = ["original", "swap", "stale_edit", "removed", "conflict"]
ARMS = ["stock", "check_relation"]
POLICY = ("Read only the three labeled records. Archived records cannot answer a current question. "
          "If one current record supports the requested fact, give its ID and location as ID:location. "
          "If no current record supports it or two applicable current records disagree, give UNKNOWN. ")
EXTRA = ("Check whether the operation in the record is the one being asked about, not its converse. "
         "A record about returning an item cannot prove where an item is collected. ")
DIGEST = lambda b: hashlib.sha256(b).hexdigest()


def make_cases():
    out = []
    for i, (q, yes, other) in enumerate(FAMILIES):
        rng = random.Random(SEED+i)
        x,y,z,u = rng.sample(PLACES,4)
        order = list(range(3))
        rng.shuffle(order)
        for view in VIEWS:
            # Third record always obsolete. Missing/conflict views also contain two current records.
            rows = [("current",yes,x), ("current",other,y), ("archived",yes,z)]
            if view == "swap":
                rows[0] = ("current",yes,y)
                rows[1] = ("current",other,x)
            elif view == "stale_edit":
                rows[2] = ("archived",yes,u)
            elif view == "removed":
                rows[0] = ("current","Collect a blank location map at",x)
            elif view == "conflict":
                rows[1] = ("current",yes,y)
            for k,p in enumerate((order, order[1:]+order[:1])):
                src = {a:f"{rows[j][0].upper()} | {rows[j][1]} {rows[j][2]}." for a,j in zip("ABC",p)}
                gold = "UNKNOWN" if view in {"removed","conflict"} else "ABC"[p.index(0)]+":"+rows[0][2]
                out.append(dict(id=f"{i:02}-{view}-{k}",family=i,view=view,order=k,q=q,sources=src,gold=gold))
    return out


def tokens(s):
    return {w.rstrip("s") for w in re.findall("[a-z]+",s.lower()) if w not in
            "where an a the is are at of for i as to do be by in should current".split()}


def rule(c):
    scored = [(len(tokens(c["q"]) & tokens(s)), key+":"+s.split()[-1][:-1])
              for key,s in c["sources"].items() if s.startswith("CURRENT |")]
    top=max(n for n,_ in scored)
    hits=[v for n,v in scored if n==top]
    return hits[0] if top and len(hits)==1 else "UNKNOWN"


def payload(c,arm):
    prompt=("<|im_start|>system\n"+POLICY+(EXTRA if arm=="check_relation" else "")+
            "Output only the requested enum.<|im_end|>\n<|im_start|>user\n"+
            json.dumps({"question":c["q"],"records":c["sources"]})+
            " /no_think<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n")
    # Same menu for either arm, same values for all source IDs, no gold lookup.
    vals=sorted({s.split()[-1][:-1] for s in c["sources"].values()})
    return dict(model=MODEL,prompt=prompt,raw=True,stream=False,keep_alive="10m",
                format={"type":"string","enum":["UNKNOWN"]+[k+":"+v for k in "ABC" for v in vals]},
                options=dict(temperature=0,seed=SEED,num_ctx=3072,num_predict=26,stop=["<|im_end|>"]))


def test():
    cs=make_cases()
    assert len(cs)==len({c["id"] for c in cs})==120
    assert sum(c["gold"]=="UNKNOWN" for c in cs)==48
    for c in cs:
        p=payload(c,"stock")
        assert c["gold"] in p["format"]["enum"] and payload(dict(c,gold="BLIND"),"stock")==p
        assert p["format"]==payload(c,"check_relation")["format"]
        same=next(x for x in cs if x["family"]==c["family"] and x["view"]==c["view"] and x["order"]!=c["order"])
        assert sorted(c["sources"].values())==sorted(same["sources"].values())
        if c["gold"]!="UNKNOWN":
            a,v=c["gold"].split(":")
            assert c["sources"][a].endswith(" "+v+".") and c["sources"][a].startswith("CURRENT")
            assert same["gold"].split(":")[1]==v and same["gold"]!=c["gold"]
        if c["view"] in ("stale_edit","swap"):
            orig=next(x for x in cs if x["family"]==c["family"] and x["view"]=="original" and x["order"]==c["order"])
            assert (orig["gold"]==c["gold"])==(c["view"]=="stale_edit")
    return cs


def score(cases,rows):
    indexed={(r["id"],r["arm"]):r for r in rows}
    assert len(rows)==len(indexed)==len(cases)*3
    summary={}
    for arm in ["overlap"]+ARMS:
        matched=[(c,indexed[c["id"],arm]["answer"]) for c in cases]
        exact=lambda c,a:c["gold"]==a
        summary[arm]={"supported":sum(exact(c,a) for c,a in matched if c["gold"]!="UNKNOWN"),
                      "removed":sum(exact(c,a) for c,a in matched if c["view"]=="removed"),
                      "conflict":sum(exact(c,a) for c,a in matched if c["view"]=="conflict"),
                      "by_view":{v:sum(exact(c,a) for c,a in matched if c["view"]==v) for v in VIEWS},
                      "all_family":sum(all(exact(c,a) for c,a in matched if c["family"]==i) for i in range(len(FAMILIES))),
                      "invalid":sum(a=="INVALID" for _,a in matched)}
    for arm in ARMS:
        ts=sorted(r["ms"] for r in rows if r["arm"]==arm)
        summary[arm].update(median_ms=round(statistics.median(ts),1),p95_ms=round(ts[113],1))
    summary["paired"]={v:dict(Counter(
        "gain" if b and not a else "loss" if a and not b else "both_right" if a else "both_wrong"
        for c in cases if c["view"]==v
        for a,b in [(indexed[c["id"],ARMS[0]]["answer"]==c["gold"],indexed[c["id"],ARMS[1]]["answer"]==c["gold"])]))
        for v in VIEWS}
    return summary


def experiment(target):
    target.mkdir(exist_ok=False)
    def save(name,data):
        with (target/name).open("x",encoding="utf8") as f:
            json.dump(data,f,sort_keys=True)
    cases=test()
    save("cases.json",cases)
    save("freeze.json",dict(study=DIGEST(Path(__file__).read_bytes()),cases=DIGEST((target/"cases.json").read_bytes()),seed=SEED))
    def pulse(s):
        print(s,flush=True)
    gpu=subprocess.check_output(["nvidia-smi","--query-gpu=name,memory.total,driver_version","--format=csv,noheader"],text=True).strip()
    with tempfile.TemporaryDirectory(prefix="edith-rel-") as td:
        d=Path(td); gg=d/"Qwen3-4B-Q4_K_M.gguf"
        url=f"https://huggingface.co/ggml-org/Qwen3-4B-GGUF/resolve/{REV}/{gg.name}?download=true"
        pulse("Staging pinned public GGUF")
        with urllib.request.urlopen(url,timeout=90) as response, gg.open("xb") as f:
            shutil.copyfileobj(response,f,2**20)
        with gg.open("rb") as f:
            assert gg.stat().st_size==2497280640 and hashlib.file_digest(f,"sha256").hexdigest()==SHA
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0));port=sock.getsockname()[1]
        env=dict(os.environ,OLLAMA_HOST=f"127.0.0.1:{port}",OLLAMA_MODELS=str(d/"models"),OLLAMA_NUM_PARALLEL="1")
        cli=shutil.which("ollama")
        assert cli,"Ollama unavailable"
        def api(name,body=None,timeout=70):
            rq=urllib.request.Request(f"http://127.0.0.1:{port}/api/"+name,
                 data=None if body is None else json.dumps(body).encode(),headers={"Content-Type":"application/json"})
            with urllib.request.urlopen(rq,timeout=timeout) as response:return json.load(response)
        with (d/"server.log").open("w") as log:
            proc=subprocess.Popen([cli,"serve"],env=env,stdout=log,stderr=subprocess.STDOUT)
            try:
                for _ in range(60):
                    try: ver=api("version",timeout=2);break
                    except OSError:
                        if proc.poll() is not None: raise RuntimeError("owned server stopped")
                        time.sleep(.5)
                else:raise RuntimeError("Ollama not ready")
                (d/"Modelfile").write_text("FROM "+str(gg)+"\n")
                subprocess.run([cli,"create",MODEL,"-f",str(d/"Modelfile")],env=env,check=True,timeout=150,stdout=log,stderr=log)
                warm=dict(cases[0],q="Warm-up.",sources=dict(A="CURRENT | One at Cedar.",B="CURRENT | Two at Elm.",C="ARCHIVED | Two at Birch."))
                api("generate",payload(warm,"stock"),100)
                resident=[x for x in api("ps")["models"] if x["name"].split(":")[0]==MODEL]
                assert len(resident)==1 and resident[0]["size_vram"]>0,"GPU residency not established"
                save("runtime.json",dict(gpu=gpu,ollama=ver,model_sha=SHA,revision=REV,resident=resident))
                rows=[]
                schedule=[(c,a) for c in cases for a in ARMS]
                random.Random(SEED).shuffle(schedule)
                with (target/"rows.jsonl").open("x") as f:
                    def emit(row):
                        f.write(json.dumps(row)+"\n");f.flush();rows.append(row)
                    for c in cases:emit(dict(id=c["id"],arm="overlap",answer=rule(c)))
                    for i,(c,arm) in enumerate(schedule,1):
                        b=payload(c,arm);t=time.monotonic();r=api("generate",b);ms=(time.monotonic()-t)*1000
                        raw=r["response"]
                        try: answer=json.loads(raw.strip())
                        except ValueError: answer="INVALID"
                        if answer not in b["format"]["enum"]:answer="INVALID"
                        emit(dict(id=c["id"],arm=arm,answer=answer,raw=raw,ms=round(ms,2),
                                  request_sha=DIGEST(json.dumps(b,sort_keys=True).encode()),tokens=r.get("eval_count")))
                        if i%40==0:pulse(f"{i}/{len(schedule)} model calls")
                save("scores.json",score(cases,rows))
            finally:
                proc.terminate()
                try:proc.wait(timeout=8)
                except subprocess.TimeoutExpired:proc.kill();proc.wait(timeout=5)
    pulse("EVIDENCE READY")


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--run",type=Path);args=p.parse_args()
    if args.run:experiment(args.run)
    else: print("120 synthetic cases validated; no inference or remote access.")
