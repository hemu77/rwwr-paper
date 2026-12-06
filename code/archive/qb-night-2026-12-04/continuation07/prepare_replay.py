"""Local packaging only. No weights, study keys, model outputs, or assistant source."""
import ast,base64,gzip,hashlib,json,sys
from pathlib import Path
P=Path(__file__).resolve().parent;R=P.parent
def notebook(name,source):
    path=P/name
    for s in ("private-key.json","restricted-key.json","owner-centroid","Qwen3.5-4B:latest"):assert s not in source
    data=json.dumps({"cells":[{"cell_type":"code","id":"evidence","metadata":{},"execution_count":None,"outputs":[],"source":[source]}],"metadata":{"kernelspec":{"display_name":"Python 3 (ipykernel)","language":"python","name":"python3"}},"nbformat":4,"nbformat_minor":5}).encode()
    if path.exists(): assert path.read_bytes()==data
    else:
        with path.open("xb") as f:f.write(data)
    return path
def pack():
    old=json.loads((R/"continuation06/QB_residual06.ipynb").read_bytes())["cells"][0]["source"][0]
    blob=next(ast.literal_eval(a.value.args[0]) for a in ast.parse(old).body if isinstance(a,ast.Assign) and getattr(a.targets[0],"id",None)=="src")
    gz=base64.b64decode(blob,validate=True);assert hashlib.sha256(gz).hexdigest() in old
    source={k:base64.b64decode(v) for k,v in json.loads(gzip.decompress(gz)).items()}
    files={k:source[k] for k in ("guest_q4.py","guest_q4_build.py","guest_run.py","wire.py","natural-requests.json","natural-dispatch-receipt.json","external-requests.json","exit-requests.json")}
    files["asset-index.json"]=json.dumps([q for q in json.loads(source["asset-index.json"]) if q["format"]=="q4" and q["reader"] in ("qwen3","ministral")]).encode()
    files["guest_run.py"]=files["guest_run.py"].split(b"\ndef serve(")[0]+b"\n"
    g=source["guest_q4.py"].decode().split("\ndef main():")[0];loc={}
    marker=ast.parse((R/"continuation06/ministral_binarylog06.py").read_text()).body
    main=next(a for a in marker if isinstance(a,ast.FunctionDef) and a.name=="main")
    changes=0
    for node in main.body:
        if isinstance(node,ast.Assign) and getattr(node.targets[0],"id","") in ("before","after"):
            loc[node.targets[0].id]=ast.literal_eval(node.value)
        if isinstance(node,ast.Expr) and isinstance(node.value,ast.Call) and getattr(node.value.func,"id","")=="replace":
            a,b=[loc[v.id] if isinstance(v,ast.Name) else ast.literal_eval(v) for v in node.value.args]
            assert g.count(a)==1,a;g=g.replace(a,b);changes+=1
    assert changes==4 and 'startup=f.read().decode("ascii",errors="replace")' in g
    files["guest_q4.py"]=(g+"\ndef cuda_used():return int(sp.check_output(['nvidia-smi','--query-gpu=memory.used','--format=csv,noheader,nounits'],text=True).strip())\n").encode()
    files["guest_replay.py"]=(P/"guest_replay.py").read_bytes()
    for n,v in files.items():
        if n.endswith(".py"):compile(v,n,"exec")
    assert hashlib.sha256(files["natural-requests.json"]).hexdigest()==json.loads(files["natural-dispatch-receipt.json"])["request_sha256"]
    bundle=gzip.compress(json.dumps({k:base64.b64encode(v).decode() for k,v in files.items()},separators=(",",":")).encode(),mtime=0)
    line="import base64,hashlib,gzip,json,sys,subprocess as sp\nfrom pathlib import Path\nassert sys.platform=='linux' and Path('/dev/nvidiactl').exists()\n"
    line+="b=base64.b64decode("+repr(base64.b64encode(bundle).decode())+");assert hashlib.sha256(b).hexdigest()=="+repr(hashlib.sha256(bundle).hexdigest())+"\n"
    line+="p=Path.cwd()/'qb07-recovery';p.mkdir(exist_ok=False)\nfor n,v in json.loads(gzip.decompress(b)).items():\n assert Path(n).name==n\n (p/n).write_bytes(base64.b64decode(v,validate=True))\n"
    line+="print(sp.check_output([sys.executable,'guest_replay.py'],cwd=p,text=True));print('No compiler or model started. Verify the private probe outside the guest first.')"
    print(notebook("QB07_verified_storage.ipynb",line).name,len(bundle),"bytes; no label files, BF16 models or Qwen3.5 dispatch")
if __name__=="__main__":pack()
