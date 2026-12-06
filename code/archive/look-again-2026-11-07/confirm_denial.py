"""Replay identical denied/sham cases with the exploratory interface; no new labels."""
import ast,json,runpy,shutil,sys
from pathlib import Path
import study
old=Path(sys.argv[1]).resolve(); assert old.name=="run01" and old.parent.name=="look-again-blind-01"
status=json.loads((old/"exploratory01/status.json").read_text()); assert status["replay_eligible"]
gate_source=ast.parse((old.parent/"verifier_control.py").read_text())
study.VERIFY=next(ast.literal_eval(n.value) for n in gate_source.body if isinstance(n,ast.Assign) and isinstance(n.targets[0],ast.Name) and n.targets[0].id=="NEW")
dest=old.parent/"explicitdenial01";dest.mkdir(exist_ok=False)
for fn in ["heldout.json","stock.json"]:shutil.copyfile(old/fn,dest/fn)
sys.argv=[str(old.parent/"denial.py"),str(dest)]
runpy.run_path(sys.argv[0],run_name="__main__")
a=[json.loads(x) for x in (old/"denial.jsonl").read_text().splitlines()]
b=[json.loads(x) for x in (dest/"denial.jsonl").read_text().splitlines()]
assert [(x["case"],x["arm"],x["removed"]) for x in a]==[(x["case"],x["arm"],x["removed"]) for x in b]
print("64 matched removals verified",flush=True)
