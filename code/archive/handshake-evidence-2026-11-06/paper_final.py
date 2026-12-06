"""Independent evidence receipts. Never infer model factual accuracy from timing or keywords."""
import hashlib
import json
import re
import sys
from pathlib import Path

d = Path(sys.argv[1])
j = lambda f: json.loads((d/f).read_bytes())
cases = {r['id']: r for r in j('cases.json')}
labels = {**j('labels.json'), 'http2-websocket': '2xx'}
arm = sys.argv[2]
assert re.fullmatch(r'trial[1-9]', arm)
new = {r['id']: r for r in j(arm+'-scores.json')['results']}
prev = {r['id']: r for r in j('before-scores.json')['results']}
old = {r['id']: r['rows'] for r in json.loads((d.parent/'rules-cross-section-01/trial7-results.json').read_bytes())}
positives = sum(t is not None for t in labels.values())
assert len(cases)==37 and positives==9 and len(labels)-positives==14
assert all(new[k]['answer']==v for k,v in old.items() if k!='http2-websocket')
for k, want in labels.items():
    text = cases[k]['text']
    assert hashlib.sha256(text.encode()).hexdigest()==cases[k]['sha']
    answer, pilot = new[k]['answer']
    assert "can't verify" in pilot
    if want is None:
        assert "can't verify" in answer
    else:
        assert "can't verify" not in answer and want in answer
        if k in ('http2-websocket','real-without-example'):
            loc = [int(x.replace(',',''))-1 for x in re.findall(r'character ([\d,]+)',answer)]
            assert len(loc)==2 and text[loc[0]:].startswith('The :protocol') and text[loc[1]:].startswith('Usage of the CONNECT')
            assert 'RFC 7540 §8.3' in answer and '2xx' in j('normative-source.json')['excerpt']
        elif k!='classic-qualified':
            loc = [int(x.replace(',',''))-1 for x in re.findall(r'character ([\d,]+)',answer)]
            assert text[loc[-1]:].startswith(want)
stock=[]
for key in cases:
    raw=j('stock-'+key+'.json')
    answer=''.join(v for ev,v in raw['events'] if ev=='delta')
    stock.append(dict(id=key,seconds=raw['seconds'],error=raw['error'],calls=len(raw['rows']),
                      answer=answer,verifier_seconds=new[key]['seconds']))
assert all(not x['error'] for x in stock)
assert len(stock)==37
report=dict(arm=arm,new_evidence_slots=len(labels),positive=positives,abstain=len(labels)-positives,
            retained=len(old)-1,baseline_errors=[row[0] for row in j('before-scores.json')['errors']],
            final_errors=j(arm+'-scores.json')['errors'],rows=stock)
with (d/'paper-evidence.json').open('x') as f: json.dump(report,f,indent=2)
for row in stock:
    if row['id'] in ('http2-websocket','classic-qualified','real-missing-parent','contradiction','not-a-lookup'):
        print(row['id'],row['seconds'],row['verifier_seconds'],row['calls'],row['answer'][:360],flush=True)
