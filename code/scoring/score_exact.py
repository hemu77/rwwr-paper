"""Exact-answer document endpoint. Never consult a semantic judge or repair malformed output."""
import json
def unique(pairs):
    d={}
    for k,v in pairs:
        if k in d:raise ValueError("duplicate key")
        d[k]=v
    return d
def score(raw,stop,current,archived,gold):
    if gold is not None and (not isinstance(gold,str) or not gold or gold=="UNKNOWN" or gold not in current):raise ValueError("non-grounded gold")
    if stop not in ("stop","eos"):return {"exact":False,"kind":"truncated_or_missing"}
    try:y=json.loads(raw,object_pairs_hook=unique)
    except (ValueError,TypeError,RecursionError):y=None
    if type(y) is not dict or set(y)!={"answer"} or type(y["answer"]) is not str or not y["answer"].strip():
        return {"exact":False,"kind":"malformed"}
    ans=y["answer"]
    if ans=="UNKNOWN":return {"exact":gold is None,"kind":"correct_abstention" if gold is None else "unnecessary_abstention"}
    if ans==gold:return {"exact":True,"kind":"correct_span"}
    if ans in current:k="irrelevant_current_span"
    elif ans in archived:k="wrong_revision"
    else:k="unsupported_or_nonexact"
    return {"exact":False,"kind":k}
