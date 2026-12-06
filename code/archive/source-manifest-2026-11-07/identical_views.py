"""Constructive identifiability check, separate from the independent empirical holdout."""
from evidence import digest, inventory, packet
from replicate import enc


def check():
    caps=[dict(source="ledger",locator="artifact://ledger/current")]
    ids=["A","B"]; a=b"Receipt for K4: dispatch completed."; b=b"Receipt for K4: dispatch failed."
    records=[dict(id=i,source="ledger",revision=str(j),raw=t) for j,(i,t) in enumerate(zip(ids,[a,b]),1)]
    q="Does the host-pinned ledger record dispatch K4 completed? If that revision is absent use the permitted reread."
    # Raw observations, IDs, order, question, permissions and hashes stay fixed. Only the host's pin changes.
    states=[("1",a,"answer","YES"),("2",b,"answer","NO"),
            ("3",b"Replacement closed ledger for K4.","reread",caps[0]["locator"])]
    serialized={arm:[] for arm in ("true","sham","none")}; expected=[]
    for revision,canonical,decision,value in states:
        inv=inventory([dict(source="ledger",revision=revision,sha256=digest(canonical))],records)
        for arm in serialized:
            serialized[arm].append(enc(packet(q,records,caps,inv,arm)))
        matched=inv["required"][0]["matching_ids"]
        from_pin=(("reread",caps[0]["locator"]) if not matched else
                  ("answer",{"A":"YES","B":"NO"}[matched[0]]))
        assert from_pin==(decision,value)
        expected.append((decision,value))
    counts={arm:len(set(v)) for arm,v in serialized.items()}
    assert counts=={"true":3,"sham":1,"none":1} and len(set(expected))==3
    print("Distinct serialized inputs in three equally weighted states:",counts)
    print("Different correct decision/value pairs:",expected)
    print("Any policy seeing ONLY the identical bytes has at most 1/3 expected exact accuracy in this construction.")


if __name__=="__main__": check()
