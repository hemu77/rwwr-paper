"""Regression: Authorization is a shared-cache restriction, not a private-cache prerequisite."""
import json
import sys
from pathlib import Path

d = Path(sys.argv[1]).resolve()
assert d.name == 'rules-cross-section-01'
def ok(tag):
    saved = json.loads((d / f'{tag}-results.json').read_bytes())
    row = next(c for c in saved if c['id'] == 'http-cache')['rows'][1]
    return ('For a shared cache, a request containing Authorization also needs' in row
            and 'Unqualified private bars shared storage' in row
            and 'qualified private allows it after omitting the named fields' in row
            and 'A response with no-store ordinarily cannot be stored' in row)

checks = {tag: ok(tag) for tag in ('trial6','trial7')}
assert checks == {'trial6': False, 'trial7': True}, checks
with (d/'cache-scope-check.json').open('x') as f: json.dump(checks, f)
print('Shared-cache actor regression RED->GREEN:',checks)
