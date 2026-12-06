"""CyVerse research-only GPU attribution. Read-only NVML/OS observations, never synthesize host PID equality."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
import xml.etree.ElementTree as ET


def smi(args):
    return subprocess.check_output(["nvidia-smi",args,"--format=csv,noheader,nounits"],text=True,timeout=10).strip()


def compute(uuid):
    out={}
    for line in smi("--query-compute-apps=gpu_uuid,pid,used_memory").splitlines():
        g,p,m=(s.strip() for s in line.split(","))
        if g==uuid:
            if not p.isdigit() or not m.isdigit(): raise RuntimeError("unobservable GPU compute process")
            out[int(p)]=int(m)
    return out


def attribute(before,during,devices,minor,log):
    if before or len(during)!=1: raise RuntimeError("nonexclusive or ambiguous GPU process set")
    pid,memory=next(iter(during.items()))
    if memory<1024 or f"/dev/nvidia{minor}" not in devices: raise RuntimeError("missing server device/context evidence")
    hit=re.search(r"offloaded\s+(\d+)/(\d+)\s+layers to GPU",log,re.I)
    if not hit or int(hit[1])<1 or int(hit[1])!=int(hit[2]): raise RuntimeError("full model offload not proven in owned log")
    return {"visible_host_pid":pid,"allocated_mib_at_health":memory,"offloaded_layers":int(hit[1]),
            "available_layers":int(hit[2]),"offload_message":hit[0]}


class Witness:
    def __init__(self,path):
        self.path=Path(path)
        if self.path.exists(): raise FileExistsError(self.path)
        rows=ET.fromstring(subprocess.check_output(["nvidia-smi","-q","-x"],timeout=10)).findall("gpu")
        if len(rows)!=1: raise RuntimeError("expected one exposed board")
        self.uuid,self.minor,self.name=[rows[0].findtext(k) for k in ("uuid","minor_number","product_name")]
        if not self.uuid or not self.minor or not self.minor.isdigit(): raise RuntimeError("missing board identity")
        self.before=compute(self.uuid)
        if self.before: raise RuntimeError("GPU has a pre-existing compute context; refusing to attribute new work")
        self.log=tempfile.TemporaryFile()
        self.proof=None
    def verify(self,proc,exe):
        base=Path("/proc")/str(proc.pid)
        if proc.poll() is not None or not (base/"exe").samefile(exe): raise RuntimeError("wrong or dead server")
        devs=set()
        for f in (base/"fd").iterdir():
            try: target=os.readlink(f)
            except FileNotFoundError: continue
            if target.startswith("/dev/nvidia"): devs.add(target)
        log=os.pread(self.log.fileno(),4_000_000,0).decode(errors="replace")
        now=compute(self.uuid)
        self.proof={**attribute(self.before,now,devs,self.minor,log),"owned_container_pid":proc.pid,
                    "gpu_uuid":self.uuid,"minor":self.minor,"gpu_name":self.name,
                    "owned_device_descriptors":sorted(devs),"baseline_compute_pids":sorted(self.before),
                    "container_exe_matched":True,"time_verified_unix":time.time()}
    def closed(self,proc):
        try:
            if not self.proof: return
            if proc.poll() is None: raise RuntimeError("server did not exit")
            for _ in range(25):
                if self.proof["visible_host_pid"] not in compute(self.uuid):
                    self.proof["host_context_gone_after_owned_exit"]=True
                    self.proof["time_exit_verified_unix"]=time.time()
                    with self.path.open("x",encoding="utf8") as f: json.dump(self.proof,f,indent=2)
                    return
                time.sleep(.2)
            raise RuntimeError("attributed host context did not disappear")
        finally: self.log.close()


if __name__=="__main__":
    clean=({}, {98:2530},{"/dev/nvidia10"},"10","load_tensors: offloaded 37/37 layers to GPU")
    assert attribute(*clean)["visible_host_pid"]==98
    for idx,value in ((0,{1:200}), (1,{}),(1,{1:2240,2:150}),(1,{1:64}),(2,{"/dev/nvidiactl"}),
                      (3,"0"),(4,"offloaded 0/37 layers to GPU"),(4,"offloaded 16/37 layers to GPU")):
        args=list(clean);args[idx]=value
        try: attribute(*args)
        except RuntimeError: continue
        raise AssertionError((idx,value))
    print("one positive and eight rejection controls passed")
