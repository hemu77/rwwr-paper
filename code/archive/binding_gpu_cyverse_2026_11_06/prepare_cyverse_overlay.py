"""Make a NEW verifier-only overlay after checking the original kit, recording the complete diff."""
import difflib
import hashlib
import json
from pathlib import Path
import shutil
import sys

EXPECTED="a279a0eaffa608bef018845b1756c3e73c9e1e79ebf2a2a7d1d8b74f19cd0c9e"
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()


def prepare(base,dst):
    assert sha(base/"FILES.json")==EXPECTED
    m=json.loads((base/"FILES.json").read_text())
    assert all(Path(n).name==n and sha(base/n)==h for n,h in m.items())
    dst.mkdir(exist_ok=False)
    for n in m: shutil.copyfile(base/n,dst/n)
    witness=Path(__file__).resolve().with_name("cyverse_pid_verifier.py")
    shutil.copyfile(witness,dst/witness.name)
    p=dst/"stock_ab.py"; raw=p.read_bytes().decode("utf8"); old=raw.replace("\r\n","\n")
    start=old.index('        if a.device=="cuda":\n            usage=subprocess.check_output')
    end=old.index('        with a.out.open("x"',start)
    new=old[:start]+'        if witness: witness.verify(proc,a.server)\n'+old[end:]
    line='    proc=subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,'
    assert new.count(line)==1
    new=new.replace(line,'    from cyverse_pid_verifier import Witness\n'
                         '    witness=Witness(a.out.with_suffix(".device-evidence.json")) if a.device=="cuda" else None\n'
                         '    proc=subprocess.Popen(cmd,stdout=witness.log if witness else subprocess.DEVNULL,stderr=subprocess.STDOUT,')
    line='            proc.wait(timeout=10)\n    print(f"{2*len(records)}'
    assert new.count(line)==1
    new=new.replace(line,'            proc.wait(timeout=10)\n        if witness: witness.closed(proc)\n    print(f"{2*len(records)}')
    compile(new,str(p),"exec")
    p.write_bytes(new.encode())
    diff="".join(difflib.unified_diff(old.splitlines(True),new.splitlines(True),fromfile="frozen/stock_ab.py",tofile="cyverse/stock_ab.py"))
    (dst/"VERIFIER_ONLY.diff").write_bytes(diff.encode())
    files={n:sha(dst/n) for n in (*m,witness.name)}
    assert {n for n in m if m[n]!=files[n]}=={"stock_ab.py"}
    (dst/"FILES.json").write_bytes(json.dumps(files,indent=2).encode())
    print("overlay verified",sha(dst/"FILES.json"))


if __name__=="__main__": prepare(Path(sys.argv[1]),Path(sys.argv[2]))
