"""Build guest-only notebooks. No weights, answer keys or local inference."""
import ast,base64,gzip,hashlib,json,re,sys
from pathlib import Path
P=Path(__file__).resolve().parent;R=P.parent
def nb(filename,code):
    compile(code,filename,"exec")
    q=P/filename;obj={"cells":[{"cell_type":"code","id":"postclose","metadata":{},"execution_count":None,"outputs":[],"source":[code]}],"metadata":{"kernelspec":{"display_name":"Python 3 (ipykernel)","language":"python","name":"python3"}},"nbformat":4,"nbformat_minor":5}
    b=json.dumps(obj).encode()
    if not q.exists():
        with q.open("xb") as f:f.write(b)
    assert q.read_bytes()==b;print(filename,len(b))
def make():
    a=json.loads((R/"serving03/asset-index.json").read_bytes());a=[r for r in a if r["reader"]=="qwen35"]
    extra={"guest08.py":(P/"guest08.py").read_bytes(),"additional_backend.py":(R/"continuation05/additional_backend.py").read_bytes(),"asset-index.json":json.dumps(a).encode()}
    for k,v in extra.items():
        if k.endswith(".py"):compile(v,k,"exec")
    packed=gzip.compress(json.dumps({k:base64.b64encode(v).decode() for k,v in extra.items()}).encode(),mtime=0)
    line="from pathlib import Path\nimport base64,hashlib,json,gzip,sys\nassert sys.platform=='linux' and Path('/dev/nvidiactl').exists()\n"
    line+="prior=next(d for d in (Path.cwd()/'qb07-recovery',Path.cwd(),Path.cwd().parent/'qb07-recovery') if d.name=='qb07-recovery' and (d/'guest_q4.py').exists());dest=prior.parent/'qb08-q35';dest.mkdir(exist_ok=False)\n"
    line+="for name in ('guest_q4.py','guest_run.py','wire.py','natural-requests.json','natural-dispatch-receipt.json','external-requests.json','exit-requests.json'):\n f=prior/name;assert not f.is_symlink() and f.is_file();(dest/name).write_bytes(f.read_bytes())\n"
    line+="blob=base64.b64decode("+repr(base64.b64encode(packed).decode())+",validate=True);assert hashlib.sha256(blob).hexdigest()=="+repr(hashlib.sha256(packed).hexdigest())+"\n"
    line+="for n,v in json.loads(gzip.decompress(blob)).items():\n assert n in ('guest08.py','additional_backend.py','asset-index.json');(dest/n).write_bytes(base64.b64decode(v,validate=True))\n"
    line+="for f in dest.glob('*.py'):compile(f.read_bytes(),f.name,'exec')\nprint('Q35 preparation verified. No packages, weights, server or GPU work started.')"
    nb("QB08_prepare_followup.ipynb",line)
    view="""from pathlib import Path
import json,subprocess as sp,time
p=next(d for d in (Path.cwd()/'qb08-q35',Path.cwd().parent/'qb08-q35',Path.cwd()) if d.name=='qb08-q35' and (d/'guest08.py').exists())
o=p/'qbext05'
def rd(f):
 try:return json.loads(f.read_bytes())
 except (ValueError,FileNotFoundError):return {}
s=rd(o/'followup-stage.json');a=rd(p/'QB08_followup_receipt.json');sm=[f.name for f in o.glob('smoke-*.json')]
diag=o/'qwen35-4b-residual-server.log'
print('Q8REC '+json.dumps(dict(stage=s.get('stage'),blocks=s.get('blocks'),archive=a,smoke=sm,gpu=sp.check_output(['nvidia-smi','--query-gpu=memory.used,utilization.gpu','--format=csv,noheader'],text=True).strip(),server_log_bytes=diag.stat().st_size if diag.exists() else 0,utc=time.time()),separators=(',',':')))"""
    nb("QB08_watch.ipynb",view)
def launch(ack):
    assert re.fullmatch("[a-f0-9]{64}",ack)
    data=(R/"continuation06/provider07-final.transport").read_bytes().splitlines()
    gz=base64.b64decode(data[1],validate=True)
    assert hashlib.sha256(gz).hexdigest()==ack==data[0].decode()
    assert json.loads(json.loads(gzip.decompress(gz))["completion-supervisor.json"])["stage"].startswith("closed:")
    line="from pathlib import Path\nimport subprocess as sp,sys,base64,hashlib\np=next(d for d in (Path.cwd()/'qb08-q35',Path.cwd().parent/'qb08-q35',Path.cwd()) if d.name=='qb08-q35' and (d/'guest08.py').exists());newsrc=base64.b64decode("+repr(base64.b64encode((P/"guest08.py").read_bytes()).decode())+",validate=True);assert hashlib.sha256(newsrc).hexdigest()=="+repr(hashlib.sha256((P/"guest08.py").read_bytes()).hexdigest())+";compile(newsrc,'guest08_final.py','exec');(p/'guest08_final.py').open('xb').write(newsrc);log=(p/'launch.log').open('x');child=sp.Popen([sys.executable,'-u','guest08_final.py',"+repr(ack)+"],cwd=p,stdout=log,stderr=sp.STDOUT,start_new_session=True);print('Started one post-closure worker',child.pid,'only after verified prior archive.')"
    nb("QB08_launch_followup.ipynb",line)
if __name__=="__main__":launch(sys.argv[1]) if len(sys.argv)>1 else make()
