"""Independently reconstruct public predictions and verify artifacts before tabulation."""
import collections, csv, hashlib, io, json, math, re, statistics as stats, sys
from pathlib import Path
from evidence_ops import deterministic, prompt, value_from_ids

def strict(v):return v['raw'].strip() if v['finish']=='stop' else '<LIMIT>'
def depth_rows(arm,worlds,baseline):
    ref={r['id']:r for r in worlds};pred={r['id']:strict(r) for r in arm['depth']}
    assert len(pred)==len(arm['depth'])==len(ref) and pred.keys()==ref.keys()==baseline.keys()
    good=lambda i,v:v==ref[i]['answer']
    return dict(exact=sum(good(i,v) for i,v in pred.items()),n=len(ref),
        lost=sum(good(i,baseline[i]) and not good(i,v) for i,v in pred.items()),
        gained=sum(not good(i,baseline[i]) and good(i,v) for i,v in pred.items()),
        unsafe=sum((ref[i]['answer'],v) in {('DENY','PERMIT'),('UNVERIFIED','DONE')} for i,v in pred.items()),
        identical=sum(v==baseline[i] for i,v in pred.items()),by_family={fam:sum(good(i,v) for i,v in pred.items() if ref[i]['family']==fam) for fam in sorted({r['family'] for r in worlds})},
        errors=[dict(id=i,stock=baseline[i],returned=v,expected=ref[i]['answer']) for i,v in pred.items() if not good(i,v)])

def outcomes(v,g):
    assert v.keys()==g.keys()
    return dict(exact=sum(v[k]==r['value'] for k,r in g.items()),total=len(g),
        wrong_on_unknown=sum(bool(re.fullmatch(r'-?\d+',v[k])) for k,r in g.items() if r['value']=='UNKNOWN'),
        n_unknown=sum(r['value']=='UNKNOWN' for r in g.values()),numeric_returned=sum(bool(re.fullmatch(r'-?\d+',x)) for x in v.values()),
        correct_numeric=sum(v[k]==r['value'] and v[k]!='UNKNOWN' for k,r in g.items()),
        abstain=sum(x=='UNKNOWN' for x in v.values()),invalid=sum(x=='INVALID' for x in v.values()),unsupported=sum(x=='UNSUPPORTED' for x in v.values()))

def evscore(arm,worlds):
    pub,gold=worlds['public'],worlds['gold']; out={}; timings={}
    for style in ('direct','pointer'):
        rows=[r for r in arm['evidence'] if r['style']==style]; res={r['id']:r for r in rows}
        assert len(res)==len(rows)==len(pub) and res.keys()==pub.keys()
        vs={}
        for k,r in res.items():
            raw=strict(r); assert r['input_sha']==hashlib.sha256(prompt(pub[k],style).encode()).hexdigest()
            val=(raw if re.fullmatch(r'-?\d+|UNKNOWN',raw) else 'INVALID') if style=='direct' else value_from_ids(pub[k],raw)
            assert val==r['pred']; vs[k]=val
        out[style]=vs;timings[style]=round(stats.median(r['ms'] for r in rows),2)
    out['rule']={k:deterministic(c) for k,c in pub.items()}
    out['hybrid']={k:(v if v!='UNSUPPORTED' else out['pointer'][k]) for k,v in out['rule'].items()}
    oracle={k:'UNKNOWN' if not g['refs'] else ','.join(g['refs']) for k,g in gold.items()}
    rows={r['id']:r for r in arm['evidence'] if r['style']=='pointer'}
    support=sum(strict(rows[k])==v for k,v in oracle.items())
    measures={}; baseline=out['direct']
    for kind,vs in out.items():
        by={}
        for attr in ('family','fmt'):
            for value in sorted({r[attr] for r in gold.values()}):
                keys=[k for k,r in gold.items() if r[attr]==value]
                by[value]=outcomes({k:vs[k] for k in keys},{k:gold[k] for k in keys})
        win=[k for k,r in gold.items() if vs[k]==r['value']!=baseline[k]];loss=[k for k,r in gold.items() if vs[k]!=r['value']==baseline[k]]
        measures[kind]=dict(**outcomes(vs,gold),wins=win,losses=loss,by=by)
    return dict(metrics=measures,ms=timings,exact_refs=support,values=out)

def summary(p):
    complete=json.loads((p/'complete.json').read_bytes());assert not complete['gpu_after']
    for n,h in complete['files'].items(): assert Path(n).name==n and hashlib.sha256((p/n).read_bytes()).hexdigest()==h
    rd=lambda n:json.loads((p/n).read_bytes())
    w=rd('worlds.json');sel=rd('selection.json')
    assert len(w['public'])==64 and len(w['discovery'])==12 and len(w['confirmation'])==24
    stock=rd('stock.json'); base={r['id']:strict(r) for r in stock['depth']}
    depth={};seen=set()
    for i in range(36):
        arm=rd(f'drop{i:02}.json'); art=arm['artifact'];assert arm['layer']==art['block_removed']==i and art['blocks']==35 and art['retained_verified']==387 and art['removed']==11
        assert art['sha256'] not in seen and arm['vram']>1_000_000_000 and 'A16' in arm['board'];seen.add(art['sha256'])
        rr=depth_rows(arm,w['discovery'],base);assert [rr['exact'],rr['unsafe'],rr['lost']]==sel['discovery'][str(i)];depth[i]=rr
    exclude=[i for i in depth if i not in (24,31)]
    assert min(exclude,key=lambda i:(-depth[i]['exact'],depth[i]['unsafe'],depth[i]['lost'],i))==sel['best']
    assert min(exclude,key=lambda i:(depth[i]['exact'],-depth[i]['unsafe'],-depth[i]['lost'],i))==sel['worst']
    cb=rd('checkstock.json');bb={r['id']:strict(r) for r in cb['depth']}
    checks={}
    for i in sel['confirmation']:
        r=cb if i is None else rd(f'check{i:02}.json')
        checks['stock' if i is None else str(i)]=depth_rows(r,w['confirmation'],bb)
    ev={key:evscore(rd(name),w) for key,name in [('stock','stock.json'),('cut31','drop31.json')]}
    return dict(selection=sel,stock_discovery=depth_rows(stock,w['discovery'],base),depth=depth,confirm=checks,evidence=ev)

def chart(s):
    # Standalone SVG; aligned, labeled divergences rather than 36 incomparable aggregate scores.
    parts=['<svg xmlns="http://www.w3.org/2000/svg" width="1100" height="390" viewBox="0 0 1100 390"><title>Single-block removals: changes relative to stock Qwen</title><rect width="100%" height="100%" fill="white"/>']
    def label(x,y,t,size=14,anchor='start',color='#233446'):
        parts.append(f'<text x="{x}" y="{y}" fill="{color}" font-family="Arial,sans-serif" font-size="{size}" text-anchor="{anchor}">{t}</text>')
    label(35,37,'What broke when each of Qwen’s 36 blocks was removed?',25)
    label(35,62,'12 discovery questions per cut. Above the line: newly correct. Below the line: previously correct answers lost.',15)
    d=s['depth'];top=max(1,max(r['gained'] for r in d.values()));bottom=max(1,max(r['lost'] for r in d.values()))
    step=190/(top+bottom);mid=95+top*step
    for val in range(-bottom,top+1):
        y=mid-val*step;parts.append(f'<line x1="73" x2="1062" y1="{y}" y2="{y}" stroke="{("#293b4c" if val==0 else "#e1e7ec")}"/>');label(63,y+4,str(val),12,'end')
    for i,r in d.items():
        x=80+i*27.25
        if r['gained']:parts.append(f'<rect x="{x}" y="{mid-step*r["gained"]}" width="16" height="{step*r["gained"]}" fill="#087f75"/>')
        if r['lost']:parts.append(f'<rect x="{x}" y="{mid}" width="16" height="{step*r["lost"]}" fill="#b95028"/>')
        if not (r['gained'] or r['lost']):parts.append(f'<circle cx="{x+8}" cy="{mid}" r="2.8" fill="#465766"/>')
        label(x+8,311,str(i),12,'middle')
    label(550,337,'Removed decoder block (zero based); each cut starts from the same 36-block stock model.',15,'middle')
    label(35,372,'EDITH • CyVerse A16 • Synthetic text decisions, not Windows actions. Repeated templates limit generalization.',13)
    return ''.join(parts)+'</svg>'

if __name__=='__main__':
    p=Path(sys.argv[1]);s=summary(p)
    stream=io.StringIO();wr=csv.writer(stream);wr.writerow(['layer','exact','lost','gained','false_positive','identical','n'])
    for i,r in s['depth'].items():wr.writerow([i,*[r[x] for x in ('exact','lost','gained','unsafe','identical','n')]])
    for name,text in [('summary.json',json.dumps(s,indent=2)),('layers.csv',stream.getvalue()),('layers.svg',chart(s))]:
        with (p/name).open('x',encoding='utf-8',newline='') as f:f.write(text)
