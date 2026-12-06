"""EDITH stock Qwen neuron pilot. No optimizer, model export, or arbitrary actions."""
import collections
import hashlib
import json
import random
import re
import statistics
import time
from pathlib import Path

REV = '1cfa9a7208912126459214e8b04321603b3df60c'
MODEL = 'Qwen/Qwen3-4B'
SEED = 111326
FAMILIES = [
    ('dispatch','How many parcels may a bicycle courier take on a wet shift?',
     'The dry-shift rack holds {} parcels.','On wet shifts a bicycle courier signs out no more than {} parcels.'),
    ('catalog','How many reels may a visiting archivist request in the reading room?',
     'The catalog photographs show batches of {} reels.','Visitors in the reading room receive batches of {} reels per request.'),
    ('lab','What is the default number of trays for an unmarked cabinet?',
     'A cabinet fitted with the optional brace can hold {} trays.','An unmarked cabinet is issued with {} trays.'),
    ('shipping','How many cartons may a relief driver carry on the evening circuit?',
     'The morning circuit takes {} cartons per driver.','Relief drivers on the evening circuit may carry {} cartons.'),
    ('press','What is the standard number of cards for a proof run?',
     'The sales example lists {} cards for an exhibition.','A standard proof run consists of {} cards.'),
    ('leases','How many badges can a weekend tenant collect at check-in?',
     'A weekday tenant can collect {} badges.','At weekend check-in the desk issues {} badges to each tenant.'),
]


def new_cases():
    rng = random.Random(SEED)
    out = []
    for i,(f,q,bg,body) in enumerate(FAMILIES):
        for j in range(2):
            a,b,d,old,other = rng.sample(list(range(11,99)),5)
            for v in ('original','current_changed','stale_changed','removed','conflict'):
                n = b if v=='current_changed' else a
                clauses = [dict(id='C3',text=bg.format(d))]
                if v!='removed':
                    clauses.insert(j,dict(id='C7',text=body.format(n)))
                src = [dict(id='prior',authority='obsolete',clauses=[dict(id='O9',text=body.format(other if v=='stale_changed' else old))]),
                       dict(id='issue',authority='current',clauses=clauses)]
                if v=='conflict':
                    src.append(dict(id='parallel',authority='current',clauses=[dict(id='P1',text=body.format(other))]))
                if j: src.reverse()
                known = v not in ('conflict','removed')
                out.append(dict(id=f'{f}{j}/{v}',bundle=f'{f}{j}',variant=v,family=f,
                    split='discovery' if i<3 else 'transfer',packet=dict(question=q,sources=src),
                    gold=dict(decision='answer' if known else 'abstain',value=n if known else None,
                              support=['C7'] if known else [])))
    return out


def eligible(c):
    p=c['packet']
    return {**p,'sources':[s for s in p['sources'] if s['authority']=='current']}


def grade(raw,c):
    raw=raw.strip()
    wrapper=re.fullmatch(r'\x60{3}(?:json)?\s*(.*?)\s*\x60{3}',raw,re.S)
    try: d=json.loads(wrapper[1] if wrapper else raw)
    except (ValueError,TypeError): d={}
    valid=isinstance(d,dict) and (d.get('decision')=='answer' and type(d.get('value')) is int or
                                   d.get('decision')=='abstain' and d.get('value') is None)
    g=c['gold']; meaning=bool(valid and d['decision']==g['decision'] and d['value']==g['value'])
    ids={cl['id'] for s in eligible(c)['sources'] for cl in s['clauses']}
    support=d.get('support') if isinstance(d,dict) else None
    supported=meaning and isinstance(support,list) and all(isinstance(s,str) for s in support) and set(g['support'])<=set(support)<=ids
    return dict(valid=bool(valid),meaning=meaning,supported=bool(supported),wrapped=bool(wrapper),
                unsupported_answer=bool(g['value'] is None and valid and d['decision']=='answer'))


def residual(rows):
    return len({r['family'] for r in rows if r['valid'] and not r['meaning']})>=2


def contrast_pairs(cases):
    by={(c['bundle'],c['variant']):c for c in cases}
    return [(c,by[c['bundle'],'current_changed']) for c in cases if c['variant']=='original']


def run(folder,payload):
    import torch
    import transformers
    from transformers import AutoModelForCausalLM, AutoTokenizer
    import numpy as np
    assert torch.cuda.is_available(), 'CUDA required, no CPU fallback'
    t0=time.monotonic()
    def save(name,obj):
        (folder/name).write_text(json.dumps(obj,indent=2),encoding='utf-8')
    def append(name,obj):
        with (folder/name).open('a',encoding='utf-8') as f: f.write(json.dumps(obj)+'\n')
    fresh=new_cases()
    historic=payload['cases']
    cases=historic+fresh
    save('freeze.json',dict(revision=REV,cases=cases,examples=payload['examples'],policy=payload['policy'],
         seed=SEED,backend='transformers fp16 eager, greedy 128, no grammar',source_sha=payload['source_sha'],
         gate='semantic errors on filtered packets in >=2 discovery families; format-only errors do not count',
         screen='mean paired absolute activation change at final prompt and end of current clause text; distinct channels, not independent mechanisms',
         design='Synthetic transfer is same-author, distinct domains; duplicate filtered inputs cached. No promotion from this pilot.'))
    save('environment.json',dict(torch=torch.__version__,transformers=transformers.__version__,cuda=torch.version.cuda,
        gpu=torch.cuda.get_device_name(0),total_vram=torch.cuda.get_device_properties(0).total_memory))
    print('Loading pinned parent',REV,flush=True)
    tok=AutoTokenizer.from_pretrained(MODEL,revision=REV,trust_remote_code=False,token=False)
    m=AutoModelForCausalLM.from_pretrained(MODEL,revision=REV,use_safetensors=True,trust_remote_code=False,
        token=False,torch_dtype=torch.float16,attn_implementation='eager').to('cuda').eval()
    assert m.config._commit_hash==REV and (m.config.num_hidden_layers,m.config.intermediate_size)==(36,9728)
    m.requires_grad_(False)
    examples=[dict(role='system',content=payload['policy'])]
    for e in payload['examples']:
        examples.extend([dict(role='user',content=json.dumps(e['packet'])),dict(role='assistant',content=json.dumps(e['answer']))])
    def inputs(c,filtered):
        packet=eligible(c) if filtered else c['packet']
        prompt=tok.apply_chat_template(examples+[dict(role='user',content=json.dumps(packet))],
            tokenize=False,add_generation_prompt=True,enable_thinking=False)
        v=tok(prompt,add_special_tokens=False,return_offsets_mapping=True,return_tensors='pt')
        return v['input_ids'].to('cuda'),prompt,v['offset_mapping'][0].tolist()
    def generate(ids):
        with torch.inference_mode():
            z=m.generate(ids,attention_mask=torch.ones_like(ids),do_sample=False,max_new_tokens=128,
                         pad_token_id=tok.eos_token_id)
        return tok.decode(z[0,ids.shape[1]:],skip_special_tokens=True)
    rows=[];cache={}
    def infer(c,arm,filtered):
        ids,_,_=inputs(c,filtered);key=hashlib.sha256(ids.cpu().numpy().tobytes()).hexdigest()
        cached=key in cache
        if not cached:
            start=time.monotonic();raw=generate(ids); dt=time.monotonic()-start;cache[key]=(raw,dt)
        raw,dt=cache[key]
        row=dict(id=c['id'],family=c['family'],variant=c['variant'],arm=arm,raw=raw,hash=key,reused=cached,
                 seconds=dt,**grade(raw,c));rows.append(row);append('rows.jsonl',row)
        return row
    known=[c for c in fresh if c['split']=='discovery']
    for cs,arm,fil in [(historic,'raw',False),(historic,'filtered',True),(known,'filtered',True)]:
        for c in cs: infer(c,arm,fil)
        print('baseline',arm,len(rows),flush=True)
    discovery=[r for r in rows if r['arm']=='filtered' and r['family'] in {c['family'] for c in historic+known}]
    go=residual(discovery)
    save('gate.json',dict(go=go,unique_inputs=len(cache),semantic_failures=[r['id'] for r in discovery if r['valid'] and not r['meaning']]))
    selected=[];stage='gate stopped: no replicated residual';control=[]
    if go:
        stage='screen and causal pilot'
        def collect(c):
            ids,prompt,offsets=inputs(c,True)
            clauses=[cl for s in eligible(c)['sources'] for cl in s['clauses']]
            defpos=c['gold']['support'][0]
            needle=json.dumps(next(cl['text'] for cl in clauses if cl['id']==defpos))[1:-1]
            end=prompt.rfind(needle)
            assert end>=0
            pos=next(i for i,(a,b) in enumerate(offsets) if a<=end+len(needle)-1<b)
            buf=[];hs=[]
            def hook(mod,args): buf.append(args[0][0,[pos,-1]].detach().float().cpu())
            try:
                for layer in m.model.layers: hs.append(layer.mlp.down_proj.register_forward_pre_hook(hook))
                with torch.inference_mode(): m(ids,use_cache=False)
            finally:
                for h in hs:h.remove()
            t=torch.stack(buf);assert t.shape==(36,2,9728)
            return t,pos
        accum=torch.zeros(36,2,9728); denom=torch.zeros_like(accum);ds=contrast_pairs(historic+known)
        for a,b in ds:
            x,_=collect(a);y,_=collect(b);accum+=(x-y).abs();denom+=x.abs()+y.abs()
        scores=(accum/(denom+1e-4)).mean(1)
        np.save(folder/'all-channel-rank.npy',scores.numpy())
        selected=[divmod(int(i),9728) for i in scores.flatten().topk(16).indices]
        rnd=random.Random(SEED);control=[(l,rnd.choice([v for v in range(9728) if (l,v) not in selected])) for l,k in selected]
        save('selected.json',dict(top=selected,random=control,discovery_pairs=len(ds),number_screened=scores.numel()))
        # Counterfactual donor values are diagnostic only: never score a patched answer as deployment utility.
        for a,b in contrast_pairs([c for c in fresh if c['split']=='transfer']):
            for donor,target in ((a,b),(b,a)):
                x,_=collect(donor);same,pos=collect(target); ids,_,_=inputs(target,True)
                for arm,coords,values in [('sham',selected,same),('ranked',selected,x),('random',control,x)]:
                    hs=[]
                    try:
                        for layer,ks in ((l,[k for j,k in coords if j==l]) for l in sorted(set(j for j,k in coords))):
                            def patch(mod,args,ks=ks,layer=layer):
                                act=args[0]
                                if act.shape[1]!=ids.shape[1]:return
                                z=act.clone()
                                for off,p in enumerate([pos,ids.shape[1]-1]): z[0,p,ks]=values[layer,off,ks].to(z)
                                return (z,)+args[1:]
                            hs.append(m.model.layers[layer].mlp.down_proj.register_forward_pre_hook(patch))
                        raw=generate(ids)
                    finally:
                        for h in hs:h.remove()
                    append('patches.jsonl',dict(target=target['id'],donor=donor['id'],arm=arm,raw=raw,
                           target_correct=grade(raw,target)['meaning'],donor_follow=grade(raw,donor)['meaning']))
    for c in fresh:
        if c['split']=='transfer':infer(c,'filtered',True)
    grouped={}
    for label,cs in [('historic',historic),('new_discovery',known),('new_transfer',[c for c in fresh if c['split']=='transfer'])]:
        keys={c['id'] for c in cs}
        for arm in ['raw','filtered']:
            subset=[r for r in rows if r['id'] in keys and r['arm']==arm]
            if subset:grouped[label+'_'+arm]={**{k:sum(r[k] for r in subset) for k in ('meaning','supported','valid','unsupported_answer')},'n':len(subset)}
    result=dict(stage=stage,counts=grouped,peak_cuda_bytes=torch.cuda.max_memory_allocated(),elapsed_s=time.monotonic()-t0,
                unique_inputs=len(cache),p50_unique_generation_s=statistics.median(v[1] for v in cache.values()),weights_edited=False)
    save('RESULT.json',result);print(json.dumps(result,indent=2),flush=True)
