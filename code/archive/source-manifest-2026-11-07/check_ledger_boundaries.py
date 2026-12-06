"""CLI red/green replay: the original 48 receipt questions, not an independent new holdout."""
import json,sys
from replicate import prepare, typed_receipt
from sealed_author import bank


def check(use_old):
    if not use_old: from ledger_boundaries import from_packet
    misses=[]; by={}; n=0
    for c in bank():
        if "receipt" not in c: continue
        inv,_=prepare(c); expected=[c["gold"]["decision"],c["gold"]["value"]]
        if use_old: result=list(typed_receipt(c,inv))
        else:
            r=c["receipt"]
            result=list(from_packet(r["request"],r["positive"],inv,c["captures"],c["caps"]))
        n+=1; by[c["variant"]]=by.get(c["variant"],0)+int(result==expected)
        if result!=expected: misses.append([c["family"],c["id"],c["variant"],result,expected])
    assert n==48
    print(json.dumps(dict(n=n,correct=n-len(misses),by_variant=by,misses=misses)),flush=True)
    return not misses

if __name__=="__main__":sys.exit(0 if check("--old" in sys.argv) else 1)
