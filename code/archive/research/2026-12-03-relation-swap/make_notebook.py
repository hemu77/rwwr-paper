"""Build a self-contained research notebook for the CyVerse Jupyter guest."""
import hashlib
import json
from pathlib import Path

base=Path(__file__).resolve().parent
code=(base/"study.py").read_text(encoding="utf8")
proto=(base/"PROTOCOL.md").read_text(encoding="utf8")
name="EDITH_relation_swap_20261203"
work="""import json,hashlib,sys,subprocess
from pathlib import Path
from IPython.display import FileLink,display
root=Path.cwd()
run=root/'EDITH_relation_swap_20261203_run'
assert not run.exists(), 'Existing run directory: refusing to overwrite'
script=root/'EDITH_relation_swap_20261203_worker.py'
with script.open('x',encoding='utf8',newline='\\n') as f:f.write(code)
assert hashlib.sha256(script.read_bytes()).hexdigest()==expected
try:
    subprocess.run([sys.executable,'-u',str(script),'--run',str(run)],check=True,timeout=1500)
finally:
    payload={p.name:p.read_text(encoding='utf8') for p in run.glob('*') if p.is_file()}
    payload['study.py']=code
    payload['PROTOCOL.md']=protocol
    hashes={k:hashlib.sha256(v.encode()).hexdigest() for k,v in payload.items()}
    out=root/'EDITH_relation_swap_20261203_evidence.json'
    with out.open('x',encoding='utf8') as f:json.dump(dict(files=payload,sha256=hashes),f)
    print('Evidence SHA256',hashlib.sha256(out.read_bytes()).hexdigest())
    display(FileLink(out.name))
if 'scores.json' in payload:print(payload['scores.json'])
"""
cells=[]
for i,(kind,s) in enumerate([("markdown",proto),("code","code="+repr(code)+"\nprotocol="+repr(proto)+"\nexpected="+repr(hashlib.sha256(code.encode()).hexdigest())),("code",work)]):
    cell=dict(id=f"relation-{i}",cell_type=kind,metadata={},source=s.splitlines(True))
    if kind=="code":compile(s,"cell","exec");cell.update(execution_count=None,outputs=[])
    cells.append(cell)
nb=dict(nbformat=4,nbformat_minor=5,metadata=dict(kernelspec=dict(name="python3",language="python",display_name="Python 3 (ipykernel)")),cells=cells)
with (base/(name+".ipynb")).open("x",encoding="utf8") as f:json.dump(nb,f)
print(name)
