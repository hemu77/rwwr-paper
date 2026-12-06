"""Independent offsets and run integrity checks; no inference and no model grader."""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

d=Path.cwd()
assert d.name=='rfc6455-summarizer-01'
source=(d.parent/'head24-longdocs-01'/'rfc6455-source.txt').read_bytes().decode('utf-8-sig')
def read(n):return json.loads((d/(n+'.json')).read_text())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
record={}
for name in ('old-forced','fixed-forced','fixed-absent','old-natural','fixed-natural',
             'final-forced','final-absent','final-natural'):
    z=read(name)
    assert not z['error'] and z['coverage_exact'] and z['chars']==len(source), (name,z['error'])
    rs=z['rows']; assert all(r.get('injected') or r['finish']=='stop' for r in rs),name
    ans=''.join(t for k,t in z['events'] if k=='delta')
    item=dict(seconds=z['seconds'],stages=dict(Counter(r['stage'] for r in rs)),chars=z['chars'],
              source_none=sum(r['stage']=='SOURCE' and r['text'].strip().upper()=='NONE' for r in rs),answer=ans)
    if name in ('fixed-forced','final-forced'):
        offset=int(re.search(r'character ([\d,]+)',ans)[1].replace(',',''))-1
        passage=ans.split('\n\n',1)[1]
        assert source[offset:offset+len(passage)]==passage
        assert 'a server must not mask any frames' in ' '.join(passage.lower().split())
        item['verified_char']=offset+1
    if name in ('fixed-absent','final-absent'):
        assert len([r for r in rs if not r['injected']])==0 and 'No summary was produced' in ans
    if name=='final-natural':
        entries=[]
        for line in ans.splitlines()[1:]:
            topic,rest=line.removeprefix('- ').split(': ',1)
            if rest=='No supporting passage verified.':
                entries.append(dict(topic=topic,verified=False))
                continue
            match=re.fullmatch(r'(.+) \(char ([\d,]+)\)',rest);assert match
            quote,offset=match[1],int(match[2].replace(',',''))-1
            pattern=r'\s+'.join(re.escape(w) for w in quote.split())
            assert re.match(pattern,source[offset:]), (topic,offset,quote)
            entries.append(dict(topic=topic,verified=True,character=offset+1,quote=quote))
        assert len(entries)==6
        item['quotes']=entries
    record[name]=item
assert read('shutdown')['idle']==read('final-unload')['idle']==''
assert not read('shutdown')['truncation'] and not read('final-unload')['truncation']
assert read('final-tests')['code']==0
record['model']=read('model')
record['tests']=read('final-tests')['output']
b=json.dumps(record,indent=2,ensure_ascii=False).encode()
with (d/'AUDIT.json').open('xb') as f:f.write(b)
assert (d/'AUDIT.json').read_bytes()==b
manifest={p.name:sha(p) for p in sorted(d.iterdir()) if p.is_file() and p.name not in ('regression.txt','SHA256.json')}
with (d/'SHA256.json').open('x') as f:json.dump(manifest,f,indent=2)
print('Audited',len(manifest),'files; AUDIT',sha(d/'AUDIT.json'),flush=True)
for it in record['final-natural']['quotes']:print(it,flush=True)
