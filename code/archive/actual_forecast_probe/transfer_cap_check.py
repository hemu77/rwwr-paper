import json,sys
from pathlib import Path
import probe
from transfer_cases import score
from transfer_run import prompt,tool,EdithStore

def check(out):
    bank=json.loads((out/"cases.json").read_text())
    rows=json.loads((out/"gpu1.json").read_text())["results"][1:]
    ids=[r["case"] for r in rows if not r["eog"]]
    db=EdithStore(out/"receipts.sqlite")
    def ask(tag):
        if tag=="warm":return probe.make_prompt("warm")
        k,a=tag.split(":"); c=bank[k]
        return prompt(c,None if a=="raw" else tool(c["family"],c["inp"],k,db))
    def grade(tag,s):
        if tag=="warm":return probe.score_answer("warm",s)
        c=bank[tag.split(":")[0]];return score(c["family"],s,c["expected"])
    try: probe.block("off",ids,out/"cap64.json",prompt_fn=ask,score_fn=grade,prompt_limit=256,generation_limit=64)
    finally: db.close()
    rr=json.loads((out/"cap64.json").read_text())["results"][1:]
    print([(r["case"],r["eog"],r["raw"]) for r in rr])

if __name__=="__main__":check(Path(sys.argv[1]))
