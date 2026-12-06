"""Offline CPU replay from unlinked exact-score counts; no prompts, keys, network or model."""
from collections import Counter
from pathlib import Path
import hashlib, json, math, operator, sys, unittest

root = Path(__file__).resolve().parent
def read(name): return json.loads((root/name).read_bytes())
def verify():
    pinned={'results/frozen/stats.public.json':'133651d3cf0aaaaf092da32634a78465d9a7c7500a8ab44d6efb24fac84d2a54',
            'paper/figures/fig_data.json':'3f02d0af3908dec93cfadd87774aa4f857b2fc0f1b341832ae5da5e32da631f9',
            'results/runs/unlinked-outcome-counts.json':'8e30e8793ea6423e4089d7a11ee574e8c2ab043196f0741b691e26985a0b0048'}
    for path,digest in pinned.items():
        if hashlib.sha256((root/path).read_bytes()).hexdigest()!=digest:raise ValueError('Frozen input differs: '+path)
    s=read('results/frozen/stats.public.json')
    data=read('results/runs/unlinked-outcome-counts.json')
    views=data['view_order']
    hist=Counter(); other=Counter()
    for r,a,b,n in data['natural']:
        assert len(b)==4 and set(b)<=set('01-') and n>0 and not hist[r,a,b]
        hist[r,a,b]=n
    for r,d,sub,a,ok,n in data['external_and_exit']:
        assert ok in (0,1) and n>0 and not other[r,d,sub,a,ok]
        other[r,d,sub,a,ok]=n
    followup=s['post_close_followup']['formats']['q4']
    later='qwen35-4b/q4/off'
    expected_natural={(r,a) for r,arms in s['natural'].items() for a,t in arms.items() if t['observed']}
    expected_natural.update((later,a) for a,t in followup['natural'].items() if t['terminal_views'])
    assert expected_natural=={(r,a) for r,a,_ in hist}
    external={r:d for r,d in s['external'].items() if r!=later}; external[later]=followup['external']
    expected_other={(r,d,a) for r,dt in external.items() for d,arms in dt.items() for a,t in arms.items() if t['observed']}
    expected_other.update((r,'exit','host_exit_packet') for r,rows in s['exit'].items() if any(t['observed'] for t in rows.values()))
    expected_other.add((later,'exit','host_exit_packet'))
    assert expected_other=={(r,d,a) for r,d,_,a,_ in other}
    units=0
    print('Reader | arm | all four correct / lineages')
    for r in sorted({r for r,_,_ in hist}):
        follow=r=='qwen35-4b/q4/off'
        arms=s['post_close_followup']['formats']['q4']['natural'] if follow else s['natural'][r]
        for a,t in arms.items():
            masks={b:n for (rr,aa,b),n in hist.items() if (rr,aa)==(r,a)}
            observed=sum((4-b.count('-'))*n for b,n in masks.items())
            assert observed==t.get('observed',t.get('terminal_views')), (r,a,'coverage')
            row=t['allviews']
            if row is None: continue
            assert sum(masks.values())==row['n'] and '-' not in ''.join(masks)
            assert masks.get('1111',0)==row['correct'],(r,a)
            if t.get('per_view'):
                for k,v in enumerate(views):
                    assert sum(n for b,n in masks.items() if b[k]=='1')==t['per_view'][v]['correct']
            units+=1
            print(r,a,f"{row['correct']}/{row['n']}")
    for r,d,a in sorted({(r,d,a) for r,d,_,a,_ in other}):
        follow=r=='qwen35-4b/q4/off'
        src=s['post_close_followup']['formats']['q4'] if follow else None
        if d=='exit':
            table=src['exit'] if follow else s['exit'][r]
            for sub,t in table.items():
                assert sum(other[r,d,sub,a,v] for v in (0,1))==t['observed']
                if t['correct'] is not None:assert other[r,d,sub,a,1]==t['correct']
        else:
            t=(src['external'] if follow else s['external'][r])[d][a]
            obs=sum(n for (rr,dd,_,aa,_),n in other.items() if (rr,dd,aa)==(r,d,a))
            assert obs==t['observed']
            if t['exact'] is not None:
                assert sum(n for (rr,dd,_,aa,v),n in other.items() if (rr,dd,aa,v)==(r,d,a,1))==t['exact']['correct']
    ref=read('paper/figures/fig_data.json')['records']
    ops={'identity':lambda x:x,'count scale':operator.mul,'sum':lambda *x:sum(x),'errors':operator.sub,'rate':operator.truediv,'percentage points':lambda x:100*x}
    ops['original n − correct + retry/missing n − correct']=lambda a,b,c,d:a-b+c-d
    for mark in ref:
        vals=[]
        for pointer in mark['pointers']:
            v=s
            for key in pointer.split('/')[1:]:
                key=key.replace('~1','/').replace('~0','~')
                v=v[int(key)] if isinstance(v,list) else v[key]
            vals.append(v)
        actual=ops[mark['operation']](*vals)
        assert (actual is None and mark['value'] is None) or (
            isinstance(actual,(int,float)) and isinstance(mark['value'],(int,float))
            and math.isclose(actual,mark['value'],abs_tol=1e-12)),mark['label']
    for name in ('stats','scoring','labels','harness'):sys.path.insert(0,str(root/'code'/name))
    suite=unittest.defaultTestLoader.loadTestsFromNames(['test_grid','test_agreement','test_stats','test_secondary','test_wire','test_numeric_rules'])
    if not unittest.TextTestRunner(verbosity=0).run(suite).wasSuccessful():raise SystemExit(1)
    print(f'{units} complete document arms; external and exit counts matched; {len(ref)} figure values matched.')
if __name__=='__main__':
    if not __debug__:raise SystemExit('Run without -O; checks use assertions.')
    verify()
