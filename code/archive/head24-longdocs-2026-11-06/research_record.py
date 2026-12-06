"""Re-grade persisted replies and input hashes. Blind codes must be graded before opening the key."""
import collections,csv,hashlib,io,json,secrets,statistics,sys
from pathlib import Path
import head_cases as hc,long_cases as lc

def put(path,data):
    b=data if isinstance(data,bytes) else data.encode()
    with path.open('xb') as f:f.write(b)
    assert path.read_bytes()==b
def freeze_blind(p,beyond=False):
    rd=lambda n:json.loads((p/n).read_bytes())
    tag='extended' if beyond else 'primary';items=[]
    if beyond:
        for k,v in rd('beyond-context.json')['arms'].items():items.append((k,'rfc6455',v['final']))
    else:
        for name in ('longstocka','longcut31','longstockb'):
            for v in rd(name+'.json')['long']:
                if v['id'].endswith('-prose'):items.append(('cut' if name=='longcut31' else 'stock',v['id'].split('-')[0],v))
    assert len(items)==(2 if beyond else 4)
    secrets.SystemRandom().shuffle(items)
    labels={};show={}
    for j,(model,doc,row) in enumerate(items):
        code=tag+'-'+chr(65+j);labels[code]=model;show[code]=dict(doc=doc,text=row['text'],finish=row['finish'])
    put(p/f'blind-{tag}.json',json.dumps(show,indent=2));put(p/f'key-{tag}.json',json.dumps(labels,indent=2))
    return show

def chart(heads,stock):
    # Counts, not probabilities. Stacked only among stock-correct report pairs.
    s=['<svg xmlns="http://www.w3.org/2000/svg" width="1030" height="320"><title>Matched single-head removal losses, block 24</title><rect width="100%" height="100%" fill="white"/>']
    def text(x,y,v,sz=13,an='start'):
        s.append(f'<text x="{x}" y="{y}" text-anchor="{an}" font-family="Arial,sans-serif" font-size="{sz}" fill="#243747">{v}</text>')
    text(28,34,'Which block-24 head removals broke a stock-correct report pair?',23)
    text(28,57,f'{stock} stock-correct pairs per head. Dark: digits joined in order. Hatched: a different exact-answer loss.')
    s.append('<defs><pattern id="lines" patternUnits="userSpaceOnUse" width="5" height="5"><rect width="5" height="5" fill="#ece2cb"/><path d="M0,5 L5,0" stroke="#916c28"/></pattern></defs>')
    maximum=max(1,max(v['loss'] for v in heads.values()));step=145/maximum
    for y in range(maximum+1):
        at=230-y*step;s.append(f'<line x1="50" x2="992" y1="{at}" y2="{at}" stroke="#d5dfe4"/>');text(42,at+4,y,12,'end')
    for j in range(32):
        v=heads[j];x=56+j*29
        if v['loss']:
            s.append(f'<rect x="{x}" y="{230-v["loss"]*step}" width="17" height="{v["loss"]*step}" fill="url(#lines)"/>')
            s.append(f'<rect x="{x}" y="{230-v["joined"]*step}" width="17" height="{v["joined"]*step}" fill="#305675"/>')
        else:s.append(f'<circle cx="{x+8}" cy="230" r="2.4" fill="#455562"/>')
        text(x+8,253,j,12,'middle')
    text(515,283,'Removed output head, zero based. Each intervention starts from the same Q4_K_M parent.',14,'middle')
    return ''.join(s)+'</svg>'

def core(p):
    rd=lambda n:json.loads((p/n).read_bytes());end=rd('COMPLETE.json');assert end['gpu_after']=='' and end['truncation_warnings']==[]
    for n,h in end['files'].items():assert n==Path(n).name and hashlib.sha256((p/n).read_bytes()).hexdigest()==h
    fx=rd('fixtures.json');dis,val=fx['dis'],fx['val'];K=len(dis);B=rd('stock.json')['short'];F=rd('alloff.json')['short']
    def compare(rows,qs,base):
        assert len(rows)==len(qs)==len(base)
        count=collections.Counter();sep={};flips=[]
        for r,q,b in zip(rows,qs,base):
            assert r['id']==q['id']==b['id'] and r['input_sha']==b['input_sha']==hashlib.sha256(hc.pack(q['q']).encode()).hexdigest()
            o=hc.classify(q,r['text'],r['finish']);assert o==r['outcome'];bo=b['outcome'];group=q['cat'];count[group+'_n']+=1;count[group+'_exact']+=o=='exact'
            if group=='pair':
                sep.setdefault(q['sep'],[0,0,0]);v=sep[q['sep']];v[0]+=1;v[1]+=o=='exact';v[2]+=o=='joined'
                if bo=='exact':count['joined']+=o=='joined';count['loss']+=o!='exact'
                if bo!='exact':count['gain']+=o=='exact'
            else:count['control_loss']+=bo=='exact' and o!='exact'
            if bo!=o:flips.append([q['id'],bo,o])
        return {**{n:count[n] for n in ('pair_n','pair_exact','control_n','control_exact','loss','joined','gain','control_loss')},'sep':sep,'flips':flips}
    sel=rd('selection.json');heads={};groups={}
    for i in range(32):
        a=rd(f'h{i:02}.json');assert a['heads']==[i] and a['artifact']['decoded_coefficients_checked']==10485760
        heads[i]=compare(a['short'],dis,B[:K]);v=heads[i];assert [v[z] for z in ('joined','loss','control_loss')]==sel['scores'][str(i)]
    for i in range(8):
        a=rd(f'g{i}.json');assert a['heads']==list(range(4*i,4*i+4))
        groups[i]=compare(a['short'],dis,B[:K]);v=groups[i];assert [v[z] for z in ('joined','loss','control_loss')]==sel['groups'][str(i)]
    rk=lambda d:sorted(d,key=lambda i:(-d[i]['joined'],-d[i]['loss'],d[i]['control_loss'],i))
    assert rk(heads)[:2]==[sel['a'],sel['b']] and rk(groups)[0]==sel['group']
    conf={'stock':compare(B[K:],val,B[K:]),'alloff':compare(F[K:],val,B[K:])}
    for n in ('dela','delb','deltwo','onlya','onlyb','onlytwo','delgroup','restored'):
        r=rd(n+'.json')['short'];conf[n]=compare(r,val,B[K:]);conf[n]['rescued_vs_alloff']=sum(q['cat']=='pair' and b['outcome']!='exact' and x['outcome']=='exact' for x,b,q in zip(r,F[K:],val))
    assert all((x['text'],x['finish'])==(b['text'],b['finish']) for x,b in zip(rd('restored.json')['short'],B[K:]))
    docs=fx['docs'];gold={r['id']:r for r in fx['long']};runs={'stock':rd('longstocka.json')['long']+rd('longstockb.json')['long'],'cut':rd('longcut31.json')['long']}
    docsum={}; allvals={}
    for k,rr in runs.items():
        assert len(rr)==len(gold)==len(set(r['id'] for r in rr));counts=collections.defaultdict(list);lat=collections.defaultdict(list);answers={}
        for u in rr:
            r=gold[u['id']];case={**r,'text':docs[r['doc']]};assert u['input_sha']==hashlib.sha256(lc.prompt(case).encode()).hexdigest()
            assert u['independent_tokens']==r['nt'] and 2000<=r['nt']<16384-r['cap']
            v=lc.grade(r,u['text'],u['finish']);assert u['slots']==v
            if v is not None:
                counts[r['typ']].extend(v);answers[r['id']]=[int(b) for b in v]
                if r['typ']=='digest':counts['digest_all'].append(all(v))
            lat[r['typ']].append(u['ms'])
        docsum[k]=dict(grades={a:[sum(v),len(v)] for a,v in counts.items()},median_seconds={a:round(statistics.median(v)/1000,3) for a,v in lat.items()},field_scores=answers,terminal=sum(r['finish']=='stop' for r in rr))
        allvals[k]={v['id']:v for v in rr}
    wins=[];loss=[]
    for k in docsum['stock']['field_scores']:
        for ix,(a,b) in enumerate(zip(docsum['stock']['field_scores'][k],docsum['cut']['field_scores'][k])):
            if a!=b:(wins if b else loss).append([k,ix])
    nt=[x['nt'] for x in gold.values()]
    return dict(heads=heads,groups=groups,selection=sel,discovery_stock=compare(B[:K],dis,B[:K]),discovery_alloff=compare(F[:K],dis,B[:K]),confirmation=conf,
                long_docs=docsum,win_slots=wins,lost_slots=loss,input_minmax=[min(nt),max(nt)],ollama_pn_minmax=[min(v['pn'] for rr in runs.values() for v in rr),max(v['pn'] for rr in runs.values() for v in rr)],version=end['version'])

if __name__=='__main__':
    p=Path(sys.argv[1]);s=core(p);put(p/'regraded.json',json.dumps(s,indent=2));put(p/'heads.svg',chart(s['heads'],s['discovery_stock']['pair_exact']))
    out=io.StringIO();w=csv.writer(out);w.writerow(['head','pair_exact','pair_loss','new_join','control_loss','control_exact'])
    for i,v in s['heads'].items():w.writerow([i,*[v[k] for k in ('pair_exact','loss','joined','control_loss','control_exact')]])
    put(p/'heads.csv',out.getvalue())
