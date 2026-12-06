"""Construct a private, key-free residual reader notebook. Never starts inference locally."""
import base64, gzip, hashlib, json, sys
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parent
old=root/"continuation05"
sys.path.insert(0,str(old))
from score_snapshot import transport,summarize

def put(path,data):
    if path.exists():
        assert path.read_bytes()==data,path.name
    else:
        with path.open("xb") as f:f.write(data)

def edit(src,a,b):
    assert src.count(a)==1,a
    return src.replace(a,b)

def main():
    d,h=transport(old/"verified-dual-4dba50be3afa.transport")
    for fn in ("qwen3-4b-natural-bf16-on.jsonl","qwen3-4b-bf16-on.jsonl"):
        raw=(Path.home()/"Downloads"/fn).read_bytes().decode()
        assert raw.startswith(d[fn]) and raw.endswith("\n"),fn
        d[fn]=raw
    z=gzip.compress(json.dumps(d,ensure_ascii=False,separators=(",",":")).encode(),mtime=0)
    hf=hashlib.sha256(z).hexdigest()
    previous=here/"provider05-final.transport"
    put(previous,hf.encode()+b"\n"+base64.b64encode(z)+b"\n")
    stats=summarize(previous);put(here/"provider05-stats.json",(json.dumps(stats,indent=2)+"\n").encode())
    skip=[]
    for fn in ("qwen3-4b-natural-bf16-on.jsonl","qwen3-4b-bf16-on.jsonl"):
        for l in d[fn].splitlines():
            x=json.loads(l)
            if "reply" in x:skip.append([x["id"],x["arm"],x["logical_sha256"]])
    assert len(skip)==len(set(map(tuple,skip)))
    files={n:(old/n).read_bytes() for n in ("guest_setup.py","guest_run.py","guest_q4.py","external-requests.json","natural-dispatch-receipt.json")}
    for n in ("asset-index.json","exit-requests.json","wire.py"):files[n]=(root/"serving03"/n).read_bytes()
    files["natural-requests.json"]=(old/"freeze-B/natural-requests.json").read_bytes()
    files["qwen3-on-completed-ids.json"]=json.dumps(skip,separators=(",",":")).encode()
    files["guest06.py"]=(here/"guest06.py").read_bytes()
    bf=(old/"additional_backend.py").read_text()
    bf=edit(bf,'if family!="qwen3-4b":cmd.append("--language-model-only")','''if family!="qwen3-4b":cmd.append("--language-model-only")
        if family=="qwen35-4b":
            cmd[cmd.index("--max-num-seqs")+1]="4"
            cmd+=["--max-num-batched-tokens","1024"]
            env.update(VLLM_WORKER_MULTIPROC_METHOD="spawn",MAX_JOBS="1",TORCHINDUCTOR_COMPILE_THREADS="1")''')
    bf=edit(bf,'time.monotonic()+300','time.monotonic()+540')
    files["additional_backend.py"]=bf.encode()
    build=(old/"guest_q4_build.py").read_text()
    build=edit(build,'timeout=2300','timeout=3650')
    build=edit(build,'binary=dest/"build/bin/llama-server";version=sp.check_output([str(binary),"--version"],text=True,stderr=sp.STDOUT,timeout=15)','''binary=dest/"build/bin/llama-server"
assert binary.is_file() and os.access(binary,os.X_OK)
vp=sp.run([str(binary),"--version"],env=env,text=True,stdout=sp.PIPE,stderr=sp.STDOUT,timeout=30)
version=vp.stdout
if not version.strip() or ("version" not in version.lower() and actual[:7] not in version.lower()):
    raise RuntimeError("no version identity: "+version[-700:])
# Identity is pinned by git and binary hash. Each actual server must separately prove CUDA offload.''')
    files["guest_q4_build.py"]=build.encode()
    gz=(old/"guest_preserve_frozen.py").read_text()
    gz=edit(gz,'for _ in range(95):','for _ in range(1 if "--once" in sys.argv else 245):')
    gz=edit(gz,'snap();time.sleep(58)','snap()\n    if "--once" not in sys.argv:time.sleep(58)')
    files["guest_preserve_frozen.py"]=gz.encode()
    for n,v in files.items():
        if n.endswith(".py"):compile(v,n,"exec")
    assert hashlib.sha256(files["natural-requests.json"]).hexdigest()==json.loads(files["natural-dispatch-receipt.json"])["request_sha256"]
    payload=gzip.compress(json.dumps({n:base64.b64encode(v).decode() for n,v in files.items()},separators=(",",":")).encode(),mtime=0)
    cell="import base64,gzip,hashlib,json,os,subprocess,sys\nfrom pathlib import Path\nassert sys.platform=='linux' and Path('/dev/nvidiactl').exists()\n"
    cell+="src=base64.b64decode("+repr(base64.b64encode(payload).decode())+",validate=True)\nassert hashlib.sha256(src).hexdigest()=="+repr(hashlib.sha256(payload).hexdigest())+"\n"
    cell+="p=Path.cwd()/'qb06-run';p.mkdir(exist_ok=False)\nfor n,v in json.loads(gzip.decompress(src)).items():\n assert Path(n).name==n\n (p/n).write_bytes(base64.b64decode(v,validate=True))\n"
    cell+="log=(p/'run06.log').open('x');proc=subprocess.Popen([sys.executable,'-u','guest06.py'],cwd=p,stdout=log,stderr=subprocess.STDOUT,start_new_session=True);print('Residual worker',proc.pid,'started. See qb06-run/run06.log; periodic receipts in qb06-run and /data/output.')"
    book={"cells":[{"cell_type":"code","id":"run06","execution_count":None,"metadata":{},"outputs":[],"source":[cell]}],"metadata":{"kernelspec":{"display_name":"Python 3 (ipykernel)","language":"python","name":"python3"}},"nbformat":4,"nbformat_minor":5}
    put(here/"QB_residual06.ipynb",json.dumps(book).encode())
    print("Final old-job replies",stats["total_unique_replies"],"already completed Qwen3 thinking rows",len(skip),"key-free notebook bytes",(here/"QB_residual06.ipynb").stat().st_size)
if __name__=="__main__":main()
