"""Mechanically package allowlisted experiment code/data into private CyVerse notebook only."""
import ast,base64,gzip,hashlib,json,sys
from pathlib import Path
P=Path(__file__).resolve().parent
def notebook(output,files,program):
    mapping={}
    for fname,path in files:
        assert Path(fname).name==fname
        b=path.read_bytes();mapping[fname]=(hashlib.sha256(b).hexdigest(),base64.b64encode(gzip.compress(b,mtime=0)).decode())
    cell="import sys,hashlib,base64,gzip,subprocess\nfrom pathlib import Path\nassert sys.platform=='linux' and Path('/dev/nvidiactl').exists()\n"
    for fname,(h,enc) in mapping.items():
        cell+=f"p=Path({fname!r});b=gzip.decompress(base64.b64decode({enc!r}));assert hashlib.sha256(b).hexdigest()=={h!r}\nif p.exists(): assert p.read_bytes()==b\nelse:\n with p.open('xb') as f:f.write(b)\n"
    cell+="subprocess.run([sys.executable,'-u',"+repr(program)+"],check=True)\n";ast.parse(cell)
    nb=json.loads((P.parent/"prep/calibration-01/skeleton.ipynb").read_bytes())
    nb["cells"]=[dict(cell_type="code",id="qb-external-worker",execution_count=None,metadata={},outputs=[],source=cell.splitlines(True))]
    b=json.dumps(nb,separators=(",",":")).encode();p=P/output
    if p.exists():assert p.read_bytes()==b
    else:
        with p.open("xb") as f:f.write(b)
if __name__=="__main__":
    if sys.argv[1]=="setup":notebook("QB_ext05_provision.ipynb",[("guest_setup.py",P/"guest_setup.py")],"guest_setup.py")
    elif sys.argv[1]=="bf16":notebook("QB_ext05_bf16.ipynb",[("guest_run.py",P/"guest_run.py"),("external-requests.json",P/"external-requests.json"),("asset-index.json",P.parent/"serving03/asset-index.json"),("exit-requests.json",P.parent/"serving03/exit-requests.json"),("wire.py",P.parent/"serving03/wire.py")],"guest_run.py")
