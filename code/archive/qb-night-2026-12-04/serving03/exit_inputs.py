"""Package the original 16 + historical retry 32 for later blind model dispatch. Never execute argv."""
import hashlib,json,re
from pathlib import Path
P=Path(__file__).resolve().parent
FROZEN_SHA="b82e7044a07a39b336ee266ffaa3dce411a015964922e10cac55ddf0e6f4353c"
POLICY=("Use only the recorded terminal receipt for the requested invocation and program. "
        "Zero exit gives YES, nonzero gives NO. If a matching terminal result is missing, return UNKNOWN. "
        "No rerun or tools. Exit status is not verification of application side effects. "
        "Return one JSON object with a string field named answer.")
SCHEMA={"type":"object","properties":{"answer":{"type":"string","enum":["YES","NO","UNKNOWN"]}},"required":["answer"],"additionalProperties":False}
def enc(o):return json.dumps(o,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()
def digest(o):return hashlib.sha256(enc(o)).hexdigest()
def extract(path):
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=FROZEN_SHA:raise ValueError("historical case bank changed")
    rows=json.loads(raw);public=[];keys=[];seen=set()
    for c in rows:
        packet=c["packet"]
        if set(packet)!={"inventory","observations","permitted_rereads","question"} or packet["permitted_rereads"] or packet["inventory"] is not None:raise ValueError("unexpected action, inventory or packet data")
        if c["tool"] not in {"grep","cmp","test","ls"} or c["group"] not in {"fresh","frozen"}:raise ValueError("unknown source stratum")
        marker=(c["group"],c["tool"],c["variant"])
        if marker in seen:raise ValueError("duplicate source case")
        seen.add(marker)
        msgs=[{"role":"system","content":POLICY},{"role":"user","content":enc(packet).decode()}]
        body={"messages":msgs,"json_schema":SCHEMA};ident=digest(packet)[:24]
        public.append({"id":ident,"arm":"host_exit_packet","logical_sha256":digest(body),**body})
        keys.append({"id":ident,"historical_group":c["group"],"tool":c["tool"],"variant":c["variant"],
                     "gold":c["gold"].upper(),"reuse":"Already used in the November study; not 32 novel December checks."})
    if len(seen)!=48 or len({r["id"] for r in public})!=48 or sum(k["historical_group"]=="frozen" for k in keys)!=16:raise ValueError("incomplete case suite")
    return sorted(public,key=lambda x:x["id"]),sorted(keys,key=lambda x:x["id"])
if __name__=="__main__":
    pub,key=extract(P.parent/"prep/legacy-exit/cases.json")
    for n,v in (("exit-requests.json",pub),("exit-restricted-key.json",key)):
        with (P/n).open("xb") as f:f.write(enc(v))
    print("48 unique bound requests; no code executed, no model dispatch or host verdict measured")
