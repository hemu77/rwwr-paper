"""Run only inside the allocated CyVerse environment; baseline is immutable."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

D = Path(sys.argv[1]).resolve()
assert D.name == 'rules-attribution-01'
old = D.parent / 'rfc6455-summarizer-01' / 'after.zip'
out = Path(tempfile.mkdtemp())
with zipfile.ZipFile(old) as z:
    assert all('..' not in k and k.startswith(('edith/', 'tests/')) for k in z.namelist())
    z.extractall(out)
assert hashlib.sha256((out / 'edith/document_analysis.py').read_bytes()).hexdigest() == 'f10cb8015a0767b5e93f99b24812792fc9511c17d1c37068bcfcba20015266db'
test = 'test_normative_rule_evidence.py'
shutil.copyfile(D / test, out / 'tests/edith' / test)
result = subprocess.run([sys.executable,'-m','pytest','-q','tests/edith/' + test],
                        cwd=out,env={**os.environ,'PYTEST_DISABLE_PLUGIN_AUTOLOAD':'1','PYTHONPATH':str(out)},
                        capture_output=True,text=True,timeout=60)
print(result.stdout, result.stderr, flush=True)
with (D / 'red.json').open('x') as f:
    json.dump({'code':result.returncode,'stdout':result.stdout,'stderr':result.stderr},f)
assert result.returncode == 1 and '3 failed' in result.stdout and 'sender must always transmit' in result.stdout
