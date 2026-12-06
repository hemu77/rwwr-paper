"""Research verifier v2. Scope and compare each authenticated ledger; never union their events."""
import json
from evidence import digest, gate


def consensus(subject, statements, *, coverage):
    """Each item: (stable evidence ID, typed subject, finding or None). Not a latest-wins policy."""
    matched = [(identifier, value) for identifier, scope, value in statements if scope == subject]
    ids = sorted({identifier for identifier, _ in matched})
    known = {value for _, value in matched if value is not None}
    if len(known) > 1:
        return "conflict", None, ids
    if not coverage or not matched or any(value is None for _, value in matched):
        return "insufficient", None, ids
    return "agreed", matched[0][1], ids


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs): raise ValueError("duplicate ledger field")
    return obj


def _load(s):
    return json.loads(s, object_pairs_hook=_unique)


def _fields(f):
    return (isinstance(f,dict) and set(f)=={"ticket","revision","target","digest"}
            and type(f["revision"]) is int
            and all(isinstance(f[k],str) and f[k] for k in ("ticket","target","digest")))


def _one(text, request, positive):
    if text.lstrip().startswith("{"):
        obj=_load(text)
        if obj["heading"] != "Closed event window": raise ValueError("unexpected ledger type")
        data=obj["entries"]
    else:
        heading,*lines=text.splitlines()
        if heading!="Closed event window": raise ValueError("unexpected ledger type")
        data=_unique([line.split(": ",1) for line in lines])
    scope=_load(data["request"]); events=_load(data["events"]); closed=data["window_complete"]
    if not _fields(scope) or scope != request or closed not in ("true","false") or not isinstance(events,list):
        raise ValueError("unbound or malformed ledger")
    observed=set()
    for e in events:
        if not isinstance(e,dict) or not _fields(e["fields"]) or e["outcome"] not in {"approved","denied","completed","failed"}:
            raise ValueError("unknown event")
        if e["fields"]==request: observed.add(e["outcome"])
    negative={"approved":"denied","completed":"failed"}[positive]
    if positive in observed and negative in observed:return None
    if positive in observed:return "YES"
    if negative in observed or closed=="true":return "NO"
    return None


def from_packet(request, positive, inv, captures, caps):
    """Host-bound inventory is mandatory. The fixture's conflict flag, aggregate events and gold are not inputs."""
    unknown=("abstain","")
    if positive not in ("approved","completed") or not _fields(request) or not inv["required"]:return unknown
    missing=gate(None,inv,caps)
    if missing is not None:return missing["decision"],missing["value"]
    by_id={c["id"]:c for c in captures}
    hashes={row["id"]:row["sha256"] for row in inv["captured"]}
    if len(by_id)!=len(captures) or len(hashes)!=len(inv["captured"]):return unknown
    statements=[]
    try:
        for pin in inv["required"]:
            if pin["state"]!="present" or not pin["matching_ids"]:return unknown
            for pid in pin["matching_ids"]:
                c=by_id[pid]
                if ((c["source"],c["revision"])!=(pin["source"],pin["revision"])
                    or digest(c["text"].encode())!=hashes[pid]):return unknown
                statements.append((pid,positive,_one(c["text"],request,positive)))
    except (ValueError,KeyError,TypeError,IndexError,AttributeError):
        return unknown
    state, value, _ = consensus(positive,statements,coverage=True)
    return ("answer",value) if state=="agreed" else unknown
