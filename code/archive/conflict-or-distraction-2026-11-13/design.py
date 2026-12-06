"""Freeze human-authored excerpts and controlled minimal pairs. No model access."""
import base64
import gzip
import json
import random
import re
import textwrap
from pathlib import Path


def excerpt(fn, phrase, start=None, end=None):
    parts = [' '.join(p.split()) for p in fn.__doc__.split('\n\n')]
    s = next(p for p in parts if phrase in p)
    if start: s = s[s.index(start):]
    if end: s = s[:s.index(end) + len(end)]
    return s


def public():
    return [
        ('textwrap-width', 'What is the default width for wrapped lines?', 70, 54,
         excerpt(textwrap.TextWrapper, 'width (default: 70)', 'width (default: 70)', 'is false)'),
         'The default width for wrapped lines is {}.', 'The default tab size for expanding tabs is {}.'),
        ('textwrap-tabs','What is the default tabsize for expanding tabs?', 8, 16,
         excerpt(textwrap.TextWrapper, 'tabsize (default: 8)', 'tabsize (default: 8)', "unless 'expand_tabs' is false."),
         'The default tabsize for expanding tabs is {}.', 'The default width for wrapped lines is {}.'),
        ('asciipad','What multiple is input padded to when Ascii85 padding is enabled?', 4, 6,
         excerpt(base64.a85encode, 'pad controls whether'),
         'When Ascii85 padding is enabled, the input is padded to a multiple of {}.',
         'When output wrapping is enabled, the character limit per line is {}.'),
        ('gzip-level','What is the default compression level for GzipFile?', 9, 5,
         excerpt(gzip.GzipFile.__init__, 'The compresslevel argument'),
         'For GzipFile the default compression level is {}.', 'For a different archival codec the default compression level is {}.'),
    ]


def cases():
    fiction = [
        ('ferry','How many crates may ride the evening ferry?',24,38,'Evening sailings carry at most {} crates.','A morning sailing may take {} crates.'),
        ('archive','How long is the loan period for a visiting reader, in days?',12,18,'Visiting readers must return material within {} days.','Staff readers may keep a loan for {} days.'),
        ('kiln','What is the approved soak duration for glazed tiles in minutes?',42,56,'Glazed tiles remain at the soak temperature for {} minutes.','Unglazed tiles stay in the kiln for {} minutes during the soak.'),
        ('garage','How many spaces are reserved for overnight vans?',17,29,'The overnight van allocation is {} spaces.','During daylight, vans are assigned {} spaces.'),
        ('print','What is the page limit for a proof copy?',35,48,'Proof copies may contain up to {} pages.','A bound sales copy may run to {} pages.'),
        ('orchestra','What is the rehearsal allowance for strings in minutes?',32,45,'The strings have {} minutes of rehearsal.','Brass players have {} minutes of rehearsal.'),
        ('theater','How many seats are reserved for captioned performances?',28,46,'At captioned performances we reserve {} seats.','Relaxed performances have a reserve of {} seats.'),
        ('tram','What is the luggage limit in kilograms on the coastal tram?',14,21,'Passengers on the coastal tram can bring {} kilograms of luggage.','The inland tram permits {} kilograms of luggage.'),
    ]
    records=[(n,q,v,w,t.format(v),t,d,'workplace') for n,q,v,w,t,d in fiction]
    records += [(*z,'cpython') for z in public()]
    out=[]
    for i,(name,q,v,w,original,active,other,split) in enumerate(records):
        old=active.format(w); distract=other.format(w)
        for j,kind in enumerate(('agree','conflict','reversed','scope','example','removed')):
            a=original if kind!='removed' else other.format(v)
            b={'agree':active.format(v),'conflict':old,'reversed':old,'scope':distract,
               'example':'Training exercise only; the following is an illustration, not a requirement: '+old,
               'removed':'For the requested setting the figure is not provided in this bulletin.'}[kind]
            flip=(i%2==0)^(kind=='reversed') if kind in ('conflict','reversed') else bool((i+j)%2)
            docs=[a,b][::-1] if flip else [a,b]
            gold=None if kind in ('conflict','reversed','removed') else v
            supports=['A','B'] if kind=='agree' else (['B' if flip else 'A'] if gold is not None else [])
            out.append(dict(id=f'{name}/{kind}',bundle=name,split=split,view=kind,
                packet=dict(question=q,sources=dict(zip(('A','B'),docs))),
                gold=dict(value=gold,any_support=supports)))
    random.Random(381349).shuffle(out)
    return out


def check(c):
    assert len(c)==72 and len({r['id'] for r in c})==72
    for row in c:
        gold=row['gold']; p=row['packet']; assert set(p)=={'question','sources'}
        for k in gold['any_support']:
            assert str(gold['value']) in re.findall(r'(?<!\w)\d+(?!\w)',p['sources'][k])
        if row['view']=='conflict':
            reverse=next(z for z in c if z['bundle']==row['bundle'] and z['view']=='reversed')
            assert list(p['sources'].values())==list(reverse['packet']['sources'].values())[::-1]
    assert sum(r['gold']['value'] is not None for r in c)==36

if __name__=='__main__':
    c=cases();check(c)
    with Path(__file__).with_name('cases.json').open('x',encoding='utf8') as f:
        json.dump(c,f,indent=2,ensure_ascii=False)
