"""Verify exported UTF-8 payload in memory before creating a new local evidence directory."""
import hashlib
import json
import re
import sys
from pathlib import Path
from recount import recount

ALLOWED={'RESULT.json','environment.json','freeze.json','rows.jsonl','gate.json','selected.json',
         'patches.jsonl','run.log','study.py','inputs.json'}


def verify(file,expected):
    assert re.fullmatch('[0-9a-f]{64}',expected)
    assert file.stat().st_size < 8_000_000
    raw=file.read_bytes()
    assert hashlib.sha256(raw).hexdigest()==expected
    v=json.loads(raw);data={n:s.encode('utf-8') for n,s in v['text_files'].items()}
    assert set(data)<=ALLOWED and set(v['hashes'])-{'all-channel-rank.npy'}==set(data)
    assert {'freeze.json','RESULT.json','environment.json','rows.jsonl','gate.json','study.py','inputs.json'}<=set(data)
    for n,b in data.items():assert hashlib.sha256(b).hexdigest()==v['hashes'][n],n
    dest=Path(__file__).resolve().parent/'downloaded-evidence'
    dest.mkdir(exist_ok=False)
    for n,b in data.items():
        with (dest/n).open('xb') as f:f.write(b)
    audit=recount(dest)
    with (dest/'independent-recount.json').open('x') as f:json.dump(audit,f,indent=2)
    print('Verified byte hashes, unique cases and scores.',json.dumps(audit['groups']))


if __name__=='__main__': verify(Path(sys.argv[1]),sys.argv[2])
