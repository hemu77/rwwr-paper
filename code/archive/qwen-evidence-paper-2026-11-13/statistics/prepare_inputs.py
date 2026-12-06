"""Assemble non-personal, immutable analysis inputs from named research exports."""
from pathlib import Path
import csv, hashlib, json, shutil, zipfile
import urllib.request
here=Path(__file__).resolve().parent; root=here.parent.parent
out=here/'inputs'; out.mkdir(exist_ok=True); log={}
def digest(b):return hashlib.sha256(b).hexdigest()
def save(name, src, rows):
    b=('\n'.join(json.dumps(r,ensure_ascii=False) for r in rows)+'\n').encode()
    (out/name).write_bytes(b);log[name]={'source':src,'sha256':digest(b),'rows':len(rows)}
def loads(b):return [json.loads(l) for l in b.splitlines()]
def small(rows,keys):return [{k:r[k] for k in keys} for r in rows]
def raw(path):return (root/path).read_bytes()
rows=[]
for key,sha in [('conflict_evidence','27eed4ee513ed89f5f5d9284aa857e5c41bd111c20f9ee0f1a5e593dbc359a52'),('format_control','c04f71095e5ebc8f3adf16c90b4cf2e42ad126122669b8dc4676599ea6d64d88')]:
    path='conflict-or-distraction-2026-11-13/EDITH_Q4_'+key+'_20261113.json';b=raw(path); assert digest(b)==sha
    package=json.loads(b);fs=package['files'];assert all(digest(v.encode())==package['sha256'][k] for k,v in fs.items())
    cases={c['id']:c for c in json.loads(fs['cases.json'])}
    for r in loads(fs['rows.jsonl']):
        c=cases[r['id']];rows.append(dict(case=c['id'],bundle=c['bundle'],view=c['view'],slice=c['split'],arm=r['arm'],value=c['gold']['value'],support=c['gold']['any_support'],output=r['answer'],seconds=r['seconds'],saved_correct=r['supported']))
save('documents.jsonl','Two digest-verified EDITH_Q4_* Nov 13 exports, cases.json + rows.jsonl.',rows)
p='qwen-layer-v2-2026-11-05/edith-layer-v2-evidence-20261105.zip'; rows=[]
with zipfile.ZipFile(root/p) as z:
    for run,entry in [('NF4','run02/responses.jsonl'),('Q4','gguf-eval-Q4_K_M/responses.jsonl')]:
        for r in loads(z.read(entry)):
            rows.append(dict(backend=run,world=r['world'],case=r['id'],family=r['family'],arm=r['arm'],expected=r['expected'],output=r['answer'],ended=r.get('eos',r.get('finish_reason')=='stop'),saved_correct=r['correct']))
save('adapter.jsonl',p+' : run02 and gguf-eval-Q4_K_M/responses.jsonl',rows)
p='windows-matched-readbacks-2026-11-08'; rows=[]
for run in ['run01','run02']:
    cases={c['id']:c for c in json.loads(raw(f'{p}/{run}/cases.json'))}
    for r in loads(raw(f'{p}/{run}/rows.jsonl')):
        c=cases[r['id']];rows.append(dict(run=run,case=r['id'],family=c['family'],arm=r['arm'],expected=c['gold'],expected_code=c['code'],verdict=r['verdict'],code=r['code'],seconds=r['seconds'],unchanged=r['sqlite_unchanged']))
save('windows.jsonl',p+'/run01 and run02; labels joined to outputs; no command contents.',rows)
p='look-again-2026-11-07/rows.jsonl';save('retrieval.jsonl',p,small(loads(raw(p)),['case','bundle','arm','variant','hit','strict','answered','dv']))
p='natural-reader-2026-11-09/run01';cases={c['id']:c for c in json.loads(raw(p+'/cases.json'))}
save('natural.jsonl',p+'/rows.jsonl and cases.json',[dict(case=r['id'],arm=r['arm'],variant=cases[r['id']]['variant'],expected=cases[r['id']]['gold'],output=r['raw'],meaning=r['scores']['meaning']) for r in loads(raw(p+'/rows.jsonl'))])
p='neuron-evidence-2026-11-13/downloaded-evidence';cases={c['id']:c for c in json.loads(raw(p+'/freeze.json'))['cases']}
save('filter.jsonl',p+'/freeze.json and rows.jsonl',[dict(case=r['id'],arm=r['arm'],split=cases[r['id']].get('split','archive'),variant=r['variant'],output=r['raw'],gold=cases[r['id']]['gold'],allowed=[v['id'] for s in cases[r['id']]['packet']['sources'] if s['authority']=='current' for v in s['clauses']],supported=r['supported']) for r in loads(raw(p+'/rows.jsonl'))])
save('patch.jsonl',p+'/patches.jsonl and freeze.json',[dict(target=r['target'],donor=r['donor'],arm=r['arm'],output=r['raw'],target_gold=cases[r['target']]['gold'],donor_gold=cases[r['donor']]['gold']) for r in loads(raw(p+'/patches.jsonl'))])
for name in ['all-channel-rank.npy','selected.json']:
    b=raw(p+'/'+name);(out/name).write_bytes(b);log[name]={'source':p+'/'+name,'sha256':digest(b)}
url='https://huggingface.co/Qwen/Qwen3-4B/resolve/1cfa9a7208912126459214e8b04321603b3df60c/config.json'
b=urllib.request.urlopen(url,timeout=20).read();assert json.loads(b)['hidden_size']==2560
(out/'config.json').write_bytes(b);log['config.json']={'source':url,'sha256':digest(b)}
(out/'manifest.json').write_text(json.dumps(log,indent=2),encoding='utf8')
print({k:v.get('rows') for k,v in log.items()})
