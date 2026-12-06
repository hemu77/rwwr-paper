"""Post-hoc mechanism study with fresh documents. No EDITH actions; source menus enumerate *all* visible rows."""
import hashlib,json,os,random,re,shutil,socket,subprocess,sys,time,urllib.request
from pathlib import Path
from weights import digest
from sweep_cut import SHA

def worlds():
    out=[]
    for family in ("lookup","withdrawn","conflict","delta"):
        for i in range(8):
            rng=random.Random("EDITH-FRESH-1106b-"+family+str(i));n=rng.sample(range(11000,89000),12); site,alt=rng.sample(["Delta Quay","Amber Yard","Copper Wharf","Raven Quay"],2)
            m1,m2=rng.choice([("April","May"),("July","August"),("October","November")])
            records=[(alt,m2,"settled","posted",n[2]),(site,m2,"budget","posted",n[3]),(site,m2,"settled","draft",n[4]),(site,m1,"budget","posted",n[5])]
            if family!="withdrawn":records.append((site,m2,"settled","posted",n[0]))
            if family=="withdrawn":records.append((site,m2,"settled","retracted",n[6]))
            if family=="conflict":records.append((site,m2,"settled","posted",n[6]))
            if family=="delta":records.append((site,m1,"settled","posted",n[1]))
            rng.shuffle(records);ids=[f"K{x}" for x in rng.sample(range(10,99),len(records))]
            lines=[]; keys={}
            for k,(s,m,f,t,v) in zip(ids,records):
                body=f"{m}; {s}; ledger={f}; tag={t}; {v} units" if i%2==0 else f"{s} submitted the {m} {f} figure as {v} units ({t})."
                lines.append(f"[{k}] {body}")
                if s==site and f=="settled" and t=="posted":keys.setdefault(m,[]).append(k)
            q=(f"For {site}, what was the change in settled units from {m1} to {m2}?" if family=="delta" else f"How many settled units can we verify for {site} in {m2}?")
            unknown=family in ('withdrawn','conflict');delta=family=='delta'
            refs=[] if unknown else ([keys[m1][0],keys[m2][0]] if delta else [keys[m2][0]])
            out.append(dict(id=f"{family}-{i}",q=q,lines=lines,ids=ids,delta=delta,gold="UNKNOWN" if unknown else str(n[0]-n[1] if delta else n[0]),refs=refs,fmt="table" if i%2==0 else "prose"))
    assert len({r['q']+'\n'.join(r['lines']) for r in out})==32
    return out

def pred(r,text,style):
    text=text.strip()
    if style=='direct':return text if re.fullmatch(r'-?\d+|UNKNOWN',text) else 'INVALID'
    try:o=json.loads(text)
    except (TypeError,ValueError):return 'INVALID'
    if type(o)!=dict or set(o)!= {'rows'} or type(o['rows'])!=list:return 'INVALID'
    a=o['rows']
    if not a:return 'UNKNOWN'
    if len(a)!=(2 if r['delta'] else 1) or any(type(k)!=str or k not in r['ids'] for k in a) or len(set(a))!=len(a):return 'INVALID'
    vals=[]
    for k in a:
        hits=re.findall(r'\b(\d+) units\b',r['lines'][r['ids'].index(k)])
        if len(hits)!=1:return 'INVALID'
        vals.append(int(hits[0]))
    return str(vals[-1]-vals[0] if r['delta'] else vals[0])

def messages(r,style):
    rule="Only posted settled records for the requested site and month count. Ignore budgets, drafts and retractions. Two conflicting posted values, or a missing posted value, mean insufficient evidence. Change means later minus earlier. "
    instr=("Output only the integer answer or UNKNOWN." if style=='direct' else 'Output only a JSON object with key "rows". Use an empty array for insufficient evidence. For a single value use one supporting row ID. For a change use the earlier then later row IDs. Do not calculate. Example syntax: {"rows":["K01"]}.')
    return "<|im_start|>system\n"+rule+instr+"<|im_end|>\n<|im_start|>user\n"+"\n".join(r["lines"])+"\n"+r["q"]+"<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
def run(root,dest):
    rows=worlds()
    for r in rows:assert pred(r,json.dumps({'rows':r['refs']}),'schema')==r['gold']
    assert digest(root/'stock.gguf')==SHA
    with socket.socket() as so:so.bind(('127.0.0.1',0));port=so.getsockname()[1]
    addr=f'127.0.0.1:{port}';env={**os.environ,'OLLAMA_HOST':addr,'OLLAMA_MODELS':str(root/'format-models'),'OLLAMA_NUM_PARALLEL':'1','OLLAMA_MAX_LOADED_MODELS':'1','OLLAMA_NO_CLOUD':'1'}
    def req(ep,d=None):
        v=urllib.request.Request('http://'+addr+'/api/'+ep,data=None if d is None else json.dumps(d).encode(),headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(v,timeout=100) as f:return json.load(f)
    log=(root/'format-server.log').open('xb');oll=shutil.which('ollama');svc=subprocess.Popen([oll,'serve'],env=env,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
    result=[];opts=dict(temperature=0,seed=1701,num_predict=48,num_ctx=3072,num_gpu=99);model="edith-fresh-stock"
    try:
        for _ in range(50):
            try:req('version');break
            except OSError:time.sleep(.3)
        mf=root/'format.Modelfile';mf.write_text('FROM '+str(root/'stock.gguf')+'\n')
        subprocess.run([oll,'create',model,'-f',str(mf)],env=env,check=True,timeout=180,stdout=log,stderr=subprocess.STDOUT)
        req('generate',dict(model=model,prompt='Say OK.',options=opts,stream=False));ps=req('ps')['models'];assert len(ps)==1 and ps[0]['size_vram']>1_000_000_000
        sequence=rows[:];random.Random(611042).shuffle(sequence)
        for j,r in enumerate(sequence):
            arms=['direct','json','schema']; arms=arms[j%3:]+arms[:j%3]
            for arm in arms:
                # Gold, references, and answerability never enter the model API call or schema.
                p=messages(r,arm);body=dict(model=model,prompt=p,raw=True,stream=False,options=opts,keep_alive='3m')
                if arm=='schema':body['format']={'type':'object','properties':{'rows':{'type':'array','items':{'type':'string','enum':r['ids']},'minItems':0,'maxItems':2 if r['delta'] else 1}},'required':['rows'],'additionalProperties':False}
                t=time.perf_counter();v=req('generate',body);ms=(time.perf_counter()-t)*1000
                result.append(dict(id=r['id'],arm=arm,raw=v['response'],finish=v['done_reason'],tokens=v['eval_count'],ms=ms,input_sha=hashlib.sha256(p.encode()).hexdigest(),pred=pred(r,v['response'],arm) if v['done_reason']=='stop' else 'INVALID'))
        req('generate',dict(model=model,keep_alive=0,stream=False))
    finally:
        svc.terminate()
        try:svc.wait(12)
        except subprocess.TimeoutExpired:svc.kill();svc.wait(5)
        log.close()
    idle=subprocess.check_output(['nvidia-smi','--query-compute-apps=pid','--format=csv,noheader'],text=True).strip()
    assert not idle and len(result)==96
    blob=json.dumps(dict(scope='post-hoc fresh-format transfer, 32 new worlds, stock only',rows=rows,results=result,options=opts,gpu_after=idle,vram=ps[0]['size_vram']),indent=2).encode()
    with (dest/'format-transfer.json').open('xb') as f:f.write(blob)
    assert (dest/'format-transfer.json').read_bytes()==blob
if __name__=='__main__':run(Path(sys.argv[1]),Path(sys.argv[2]))
