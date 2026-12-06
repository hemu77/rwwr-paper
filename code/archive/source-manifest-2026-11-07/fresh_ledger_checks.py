"""Real parser outcomes and published review records; consensus, NOT universal JSON validity or mergeability."""
import copy, hashlib, json, random, sqlite3, sys
from pathlib import Path
from urllib.request import Request, urlopen
from ledger_boundaries import consensus, from_packet
from replicate import prepare, sha
from sealed_author import bank

HERE=Path(__file__).resolve().parent

def emit(path,data):
    with path.open("x",encoding="utf8") as f:json.dump(data,f,sort_keys=True,indent=2)


def packet_controls():
    c=next(c for c in bank() if c.get("receipt") and c["gold"]["value"]=="YES")
    r=c["receipt"]; inv,_=prepare(c); caps=c["captures"]
    def judge(i,cc):return from_packet(r["request"],r["positive"],i,cc,[])
    pid=inv["required"][0]["matching_ids"][0]
    bogus=copy.deepcopy(caps); next(x for x in bogus if x["id"]==pid)["text"]+="changed"
    assert judge(inv,bogus)==("abstain","")
    assert judge(inv,list(reversed(caps)))==("answer","YES")
    assert consensus("build",[("A","build","YES"),("B","other","NO")],coverage=True)==("agreed","YES",["A"])
    assert consensus("build",[("A","build","YES"),("B","build",None)],coverage=True)[0]=="insufficient"
    assert consensus("build",[("A","build","YES")],coverage=False)[0]=="insufficient"
    assert consensus("build",[],coverage=True)[0]=="insufficient"
    assert consensus("build",[("A","build","YES"),("B","build","NO")],coverage=False)==("conflict",None,["A","B"])
    # Same source, same target: omission is negative ONLY in a bounded, complete register.
    from ledger_boundaries import _one
    scope=r["request"]; base={"request":json.dumps(scope),"events":"[]","window_complete":"false"}
    render=lambda entries:json.dumps({"heading":"Closed event window","entries":entries})
    assert _one(render(base),scope,"approved") is None
    assert _one(render({**base,"window_complete":"true"}),scope,"approved")=="NO"


def parser_pairs():
    limit=sys.get_int_max_str_digits() if hasattr(sys,"get_int_max_str_digits") else 0
    tests=[("finite-array","[0,17,-2]","agreed","YES"),("missing-comma","[1 2]","agreed","NO"),
           ("not-a-number","[NaN]","conflict",None),("infinity",'{"n":Infinity}',"conflict",None)]
    if 0<limit<=10000: tests.append(("long-integer","1"*(limit+1),"conflict",None))
    rows=[]
    with sqlite3.connect(":memory:") as cx:
        for name,text,state,value in tests:
            subject=hashlib.sha256(text.encode("ascii")).hexdigest()
            try:json.loads(text); py="YES"
            except (ValueError,RecursionError):py="NO"
            sql="YES" if cx.execute("SELECT json_valid(?)",(text,)).fetchone()[0] else "NO"
            witnesses=[("cpython-json",subject,py),("sqlite-json_valid",subject,sql)]
            result=consensus(subject,witnesses,coverage=True)
            assert result==(state,value,["cpython-json","sqlite-json_valid"]), (name, result)
            assert result==consensus(subject,witnesses[::-1],coverage=True)
            rows.append(dict(case=name,utf8=text,sha256=subject,witnesses=witnesses,result=result))
    return dict(python=sys.version,sqlite=sqlite3.sqlite_version,digit_cap=limit,rows=rows)


def fetch(repo,pr,rid,expected_sha,expected_state):
    url=f"https://api.github.com/repos/{repo}/pulls/{pr}/reviews/{rid}"
    with urlopen(Request(url,headers={"User-Agent":"EDITH-read-only-research","Accept":"application/vnd.github+json"}),timeout=5) as f:
        raw=json.load(f)
    assert (raw["id"],raw["commit_id"],raw["state"])==(rid,expected_sha,expected_state)
    assert raw["pull_request_url"]==f"https://api.github.com/repos/{repo}/pulls/{pr}"
    return dict(repo=repo,pr=pr,id=rid,actor=raw["user"]["login"],commit=raw["commit_id"],
                state=raw["state"],at=raw["submitted_at"],url=raw["html_url"])


def review_pairs():
    cp="1f63f5ba11e0012106f58db78c7f737455514c86"
    pairs=[fetch("python/cpython",10016,231389252,cp,"CHANGES_REQUESTED"),
           fetch("python/cpython",10016,232447745,cp,"APPROVED"),
           fetch("pandas-dev/pandas",37557,521644919,"e643a45682425e9c2ecac60762f992694eda1a3d","CHANGES_REQUESTED"),
           fetch("pandas-dev/pandas",37557,526662729,"50ea50a7bfaf137887ea510773920b7ab7a0e4e8","APPROVED")]
    assert pairs[0]["actor"]!=pairs[1]["actor"] and pairs[2]["actor"]==pairs[3]["actor"]
    scope=lambda r:(r["repo"],r["pr"],r["commit"])
    ev=[(r["url"],scope(r),r["state"]) for r in pairs]
    # Only claim that the two witnessed recommendations disagree. Does not require a complete PR listing.
    conflict=consensus(scope(pairs[0]),ev,coverage=False)
    assert conflict==("conflict",None,sorted(r["url"] for r in pairs[:2]))
    assert consensus(scope(pairs[0]),ev[::-1],coverage=False)==conflict
    controls=[]
    for rec in pairs[2:]:
        # Closed set = these two supplied reviews, not the repository's complete history.
        found=consensus(scope(rec),ev,coverage=True); assert found==("agreed",rec["state"],[rec["url"]])
        controls.append(found)
    return dict(records=pairs,exact_commit_conflict=conflict,revision_controls=controls)


if __name__=="__main__":
    out=HERE/"boundaries01";out.mkdir(exist_ok=False)
    packet_controls();emit(out/"parser.json",parser_pairs())
    print("CAPTURE CONTROLS AND REAL PARSER PAIRS PASSED",flush=True)
    emit(out/"reviews.json",review_pairs())
    print("TWO ISSUED OPPOSING REVIEWS AND TWO REVISION CONTROLS PASSED",flush=True)
