import os
from pathlib import Path
import subprocess
import sys
import time
import unittest
from finish_research_recovery import cleanup_group


@unittest.skipUnless(os.name=='posix' and Path('/proc').is_dir(),'Linux process-group contract')
class RecoveryProcessTests(unittest.TestCase):
    def test_child_cannot_escape_after_leader_exit(self):
        child_code='import signal,time;signal.signal(signal.SIGTERM,signal.SIG_IGN);print("ready",flush=True);time.sleep(30)'
        parent_code=f'import subprocess,sys; p=subprocess.Popen([sys.executable,"-c",{child_code!r}],stdout=subprocess.PIPE,text=True);p.stdout.readline();print(p.pid,flush=True)'
        leader=subprocess.Popen([sys.executable,'-c',parent_code],stdout=subprocess.PIPE,text=True,start_new_session=True)
        child=int(leader.stdout.readline());leader.wait(timeout=5)
        try:
            cleanup_group(leader,grace=.3)
            end=time.monotonic()+3
            while time.monotonic()<end:
                stat=Path(f'/proc/{child}/stat')
                if not stat.exists() or stat.read_text().split()[2]=='Z':break
                time.sleep(.05)
            else:self.fail('Descendant survived cleanup after its leader exited')
        finally:
            cleanup_group(leader,grace=.1)
            leader.stdout.close()


if __name__=='__main__':unittest.main()
