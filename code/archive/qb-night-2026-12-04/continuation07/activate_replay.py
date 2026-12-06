"""Build launcher only after comparing the independently retrieved probe bytes on the laptop."""
from pathlib import Path
import hashlib,sys
from prepare_replay import notebook
probe=Path.home()/"Downloads/QB07_readback_probe.txt";b=probe.read_bytes()
h=hashlib.sha256(b).hexdigest();assert b.startswith(b"QB07 private readback proof ") and h==sys.argv[1] and len(b)==65
line="from pathlib import Path\nimport subprocess as sp,sys\np=next(d for d in (Path.cwd()/'qb07-recovery',Path.cwd()) if (d/'guest_replay.py').is_file());assert p.name=='qb07-recovery'\n"
line+="assert (p/'challenge.sha256').read_text()=="+repr(h)+" and not (p/'QB_ext05_frozen_transport.txt').exists() and not (p/'qbext05/readback-run.lock').exists()\n"
line+="log=(p/'recovery-run.log').open('x');child=sp.Popen([sys.executable,'-u','guest_replay.py',"+repr(h)+"],cwd=p,stdout=log,stderr=sp.STDOUT,start_new_session=True);print('Verified-storage Q4 recovery PID',child.pid)"
notebook("QB07_run_Q4_only.ipynb",line)
watch="from pathlib import Path\nimport json,subprocess as sp,time\np=next(d for d in (Path.cwd()/'qb07-recovery',Path.cwd()) if (d/'guest_replay.py').is_file());o=p/'qbext05'\nr=lambda f:json.loads(f.read_bytes()) if f.is_file() else {}\ns=r(o/'completion-supervisor.json');a=r(p/'QB07_recovery_receipt.json');print('Q7REC '+json.dumps(dict(stage=s.get('stage'),blocks=s.get('blocks'),archive=a,gpu=sp.check_output(['nvidia-smi','--query-gpu=memory.used,utilization.gpu','--format=csv,noheader'],text=True).strip(),utc=time.time()),separators=(',',':')))"
notebook("QB07_watch.ipynb",watch)
print("Local probe checksum verified; prepared only Q4 launcher and read-only progress view.")
