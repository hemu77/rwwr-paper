"""Hold numerals and positions fixed, independently switch the field asked for and labels."""
import random
import re

PAIRS = [(284, 731), (856, 312), (643, 648), (925, 205)]
LAYOUTS = {
    "fields": "North / June / closed tickets\n{p}: {a}\n{q}: {b}",
    "columns": "June closed tickets\nregion | {p} | {q}\nSouth | 450 | 407\nNorth | {a} | {b}",
    "transposed": "June closed tickets\nfield | South | North\n{p} | 450 | {a}\n{q} | 407 | {b}",
    "revisions": "North / June / closed tickets\nCurrent signed report: {p}={a}; {q}={b}.\n"
                 "Superseded draft (not current): actual=514; forecast=591.",
    "two_panes": "Closed tickets dashboard export\nLEFT PANE: North / June\n{p}: {a}\n{q}: {b}\n"
                 "RIGHT PANE (selected): North / July\nactual: 782\nforecast: 293",
    "legend": "June closed tickets. Legend: X = {p}; Y = {q}.\nregion | Y | X\n"
              "South | 407 | 450\nNorth | {b} | {a}",
}
FIELDS = ("actual", "forecast")
def cid(layout, i, swap, field):
    return f"{layout}-{i}-{swap}-{field}"

def cases():
    out = {}
    for layout,template in LAYOUTS.items():
        for i,(a,b) in enumerate(PAIRS):
            for swap in (0,1):
                p,q = FIELDS[swap],FIELDS[1-swap]
                report = template.format(p=p,q=q,a=a,b=b)
                for field in FIELDS:
                    out[cid(layout,i,swap,field)] = dict(layout=layout,pair=i,swap=swap,field=field,
                        report=report,expected=str(a if p==field else b),
                        prompt=("<|im_start|>system\nAnswer the user's question using only the report. "
                                "Reply with a single integer.<|im_end|>\n<|im_start|>user\n"+report+
                                f"\nWhat is the {field} closed-ticket count for North in June, using the current report?"
                                "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"))
    return out

def design_check(c):
    assert len(c)==96 and len(set(v["prompt"] for v in c.values()))==96
    for l in LAYOUTS:
        for i,(a,b) in enumerate(PAIRS):
            for f in FIELDS:
                x,y = (c[cid(l,i,s,f)] for s in (0,1))
                assert sorted([x["expected"],y["expected"]])==sorted(map(str,(a,b)))
                assert re.findall(r"\d+",x["prompt"])==re.findall(r"\d+",y["prompt"])
                assert x["prompt"].split("\nWhat is the ")[1]==y["prompt"].split("\nWhat is the ")[1]
            for s in (0,1):
                x,y = (c[cid(l,i,s,f)] for f in FIELDS)
                assert x["report"]==y["report"] and x["prompt"].replace("What is the actual","What is the forecast")==y["prompt"]
    assert c[cid("legend",0,1,"actual")]["expected"]=="731"
    assert "North | 731 | 284" in c[cid("legend",0,1,"actual")]["report"]

def order(c):
    keys=list(c)
    random.Random(11903).shuffle(keys)
    return keys
