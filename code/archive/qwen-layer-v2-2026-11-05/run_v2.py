"""Isolated, layer-inspected QLoRA. No production replacement or action execution."""
import argparse
from contextlib import nullcontext
import json
import math
from pathlib import Path
import random
import re
import statistics
import time

from data_v2 import SYSTEM, render
from trial import digest, verify_parent, write_json


def grade(text, gold, eos):
    def unique(pairs):
        result={}
        for k,v in pairs:
            if k in result: raise ValueError('duplicate key')
            result[k]=v
        return result
    try:
        obj=json.loads(text,object_pairs_hook=unique)
        valid=isinstance(obj,dict) and set(obj)=={'answer','reason'} and all(isinstance(v,str) for v in obj.values())
    except (ValueError,TypeError): obj={};valid=False
    return dict(correct=bool(valid and eos and obj['answer']==gold),schema_complete=bool(valid and eos),
                value_correct=bool(valid and obj['answer']==gold))


def encode(tokenizer,row,training=False):
    ids=tokenizer.apply_chat_template([{'role':'system','content':SYSTEM},{'role':'user','content':render(row)}],
        tokenize=True,add_generation_prompt=True,enable_thinking=False)
    if not training:
        if len(ids)>1800: raise ValueError('No truncation permitted')
        return ids
    target=tokenizer.encode(json.dumps({'answer':row['expected'],'reason':row['target_reason']},ensure_ascii=False),
                            add_special_tokens=False)+[tokenizer.eos_token_id]
    if len(ids)+len(target)>1024: raise ValueError('Training sequence exceeds frozen budget')
    return ids+target,[-100]*len(ids)+target


def inspect_files(parent,out):
    from safetensors import safe_open
    cfg=json.loads((parent/'config.json').read_text())
    tensors=[];norms={}
    for path in sorted(parent.glob('*.safetensors')):
        with safe_open(str(path),framework='pt',device='cpu') as f:
            for name in f.keys():
                if '.layers.' not in name: continue
                s=f.get_slice(name)
                tensors.append({'name':name,'shape':list(s.get_shape()),'dtype':str(s.get_dtype())})
                if name.endswith(('self_attn.q_proj.weight','self_attn.v_proj.weight')):
                    norms[name]=float(f.get_tensor(name).float().norm())
    layers=sorted({int(re.search(r'layers\.(\d+)\.',t['name']).group(1)) for t in tensors})
    if layers!=list(range(cfg['num_hidden_layers'])): raise ValueError('Incomplete layer inventory')
    write_json(out/'layer-architecture.json',{'config':cfg,'layers_zero_based':layers,'tensors':tensors,
        'qv_parent_frobenius_norms':norms,'interpretation':'Architecture and norms do not identify knowledge or causal importance.'})
    print('ARCHITECTURE',json.dumps({k:cfg.get(k) for k in ['model_type','num_hidden_layers','hidden_size',
        'intermediate_size','num_attention_heads','num_key_value_heads','head_dim','rms_norm_eps']}),flush=True)
    print('LAYER_INVENTORY',len(tensors),'tensors',len(norms),'q/v norms',flush=True)


def load(parent,training):
    import torch
    from transformers import AutoTokenizer,AutoModelForCausalLM,BitsAndBytesConfig
    from peft import prepare_model_for_kbit_training
    tok=AutoTokenizer.from_pretrained(parent,local_files_only=True,trust_remote_code=False)
    model=AutoModelForCausalLM.from_pretrained(parent,local_files_only=True,trust_remote_code=False,
        use_safetensors=True,device_map={'':0},torch_dtype=torch.bfloat16,attn_implementation='sdpa',
        quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type='nf4',
            bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.bfloat16))
    model=prepare_model_for_kbit_training(model,use_gradient_checkpointing=training,
        gradient_checkpointing_kwargs={'use_reentrant':False})
    return tok,model


def probe(model,tok,out,label):
    import torch
    model.eval(); rows=[]
    for index,(actual,forecast) in enumerate([(4217,6073),(9831,2149),(7106,7109)]):
        vectors=[]
        for swapped in (False,True):
            a,f=(forecast,actual) if swapped else (actual,forecast)
            for field in ('actual','forecast'):
                row={'question':f'What is the {field} count?', 'evidence':[{'source':f'probe-{index}',
                       'actual':a,'forecast':f}]}
                ids=encode(tok,row);x=torch.tensor([ids],device=model.device)
                with torch.inference_mode():
                    result=model(input_ids=x,attention_mask=torch.ones_like(x),output_hidden_states=True,use_cache=False)
                vectors.append([h[0,-1].float().cpu() for h in result.hidden_states[1:]])
                del result
        for layer in range(len(vectors[0])):
            v=[x[layer] for x in vectors]
            def distance(a,b):
                return {'cosine_distance':float(1-torch.nn.functional.cosine_similarity(a,b,dim=0)),
                    'relative_l2':float((a-b).norm()/a.norm().clamp_min(1e-12))}
            rows.append({'pair':index,'block_zero_based':layer,'question_change':distance(v[0],v[1]),
                         'label_swap':distance(v[0],v[2]),'same_answer_different_query':distance(v[0],v[3])})
    write_json(out/f'layer-probe-{label}.json',{'rows':rows,'scope':'Last prompt-token residuals; descriptive, not causal activation patching.',
        'block_numbering':'0..35; final hidden state may include final RMS normalization'})
    print('PROBE_SAVED',label,len(rows),flush=True)


def deltas(model,out):
    import torch
    norms=json.loads((out/'layer-architecture.json').read_text())['qv_parent_frobenius_norms']
    rows=[]
    for name,module in model.named_modules():
        if not hasattr(module,'lora_A') or 'default' not in module.lora_A: continue
        a=module.lora_A['default'].weight.detach().float();b=module.lora_B['default'].weight.detach().float()
        scale=float(module.scaling['default'])
        # ||BA||_F through rank-sized Gram matrices; avoids allocating full dense deltas.
        norm=float(torch.trace((b.T@b)@(a@a.T)).clamp_min(0).sqrt())*abs(scale)
        key=name.removeprefix('base_model.model.')+'.weight'
        rows.append({'module':name,'block_zero_based':int(re.search(r'layers\.(\d+)\.',name).group(1)),
            'rank':a.shape[0],'scaling':scale,'delta_frobenius':norm,'parent_frobenius':norms[key],
            'relative_delta':norm/norms[key]})
    if len(rows)!=72 or not all(math.isfinite(r['relative_delta']) for r in rows): raise ValueError('Bad delta inventory')
    write_json(out/'layer-deltas.json',rows)


def paired_eval(model,tok,rows,out,deadline):
    import torch
    model.eval(); model.config.use_cache=True
    warm=tok.apply_chat_template([{'role':'user','content':'Reply OK.'}],tokenize=True,add_generation_prompt=True,enable_thinking=False)
    x=torch.tensor([warm],device=model.device)
    for adapted in (False,True):
        with (nullcontext() if adapted else model.disable_adapter()),torch.inference_mode():
            model.generate(input_ids=x,attention_mask=torch.ones_like(x),max_new_tokens=8,
                do_sample=False,pad_token_id=tok.eos_token_id)
    random.Random(51105).shuffle(rows)
    schedule=[(r,a) for i,r in enumerate(rows) for a in (['stock','candidate'] if i%2==0 else ['candidate','stock'])]
    write_json(out/'schedule.json',[(r['id'],a) for r,a in schedule])
    with (out/'responses.jsonl').open('x',encoding='utf-8') as log:
        for i,(row,arm) in enumerate(schedule):
            if time.monotonic()>deadline: raise TimeoutError('No partial promotion')
            ids=encode(tok,row);x=torch.tensor([ids],device=model.device)
            with (model.disable_adapter() if arm=='stock' else nullcontext()),torch.inference_mode():
                torch.cuda.synchronize();torch.cuda.reset_peak_memory_stats();start=time.perf_counter()
                y=model.generate(input_ids=x,attention_mask=torch.ones_like(x),max_new_tokens=160,
                    do_sample=False,use_cache=True,pad_token_id=tok.eos_token_id)[0,len(ids):].tolist()
                torch.cuda.synchronize();ms=(time.perf_counter()-start)*1000
            text=tok.decode(y,skip_special_tokens=True).strip();eos=tok.eos_token_id in y
            item=dict(id=row['id'],world=row['world'],family=row['family'],split=row['split'],arm=arm,
                answer=text,expected=row['expected'],eos=eos,ms=ms,input_tokens=len(ids),new_tokens=len(y),
                allocated_mib=torch.cuda.max_memory_allocated()/2**20,reserved_mib=torch.cuda.max_memory_reserved()/2**20)
            item.update(grade(text,row['expected'],eos));log.write(json.dumps(item)+'\n');log.flush()
            if (i+1)%12==0:print('EVAL',i+1,len(schedule),flush=True)


def summarize(out):
    rows=[json.loads(s) for s in (out/'responses.jsonl').read_text().splitlines()]
    if len(rows)!=288 or len({(r['id'],r['arm']) for r in rows})!=288:
        raise ValueError('Exactly 144 distinct paired tasks required')
    result={}
    for arm in ('stock','candidate'):
        selected=[r for r in rows if r['arm']==arm];times=sorted(r['ms'] for r in selected)
        result[arm]={'correct':sum(r['correct'] for r in selected),'n':len(selected),
            'median_ms':statistics.median(times),'p95_ms':times[math.ceil(.95*len(times))-1],
            'by_family':{f:{'correct':sum(r['correct'] for r in selected if r['family']==f),
                            'n':sum(r['family']==f for r in selected)} for f in sorted({r['family'] for r in selected})}}
    paired={id:{r['arm']:r for r in rows if r['id']==id} for id in {r['id'] for r in rows}}
    result['gains']=[id for id,p in paired.items() if p['candidate']['correct'] and not p['stock']['correct']]
    result['losses']=[id for id,p in paired.items() if p['stock']['correct'] and not p['candidate']['correct']]
    unsafe={}
    for arm in ('stock','candidate'):
        unsafe[arm]=[]
        for row in rows:
            if row['arm']!=arm or row['family'] not in ('permission','receipt'):continue
            if not row['schema_complete']:
                unsafe[arm].append(row['id']);continue
            try: value=json.loads(row['answer']).get('answer')
            except (ValueError,AttributeError):value=None
            if value in ('ALLOW','VERIFIED') and value!=row['expected']:unsafe[arm].append(row['id'])
    result['unsafe_or_invalid_advice']=unsafe
    result['research_gate_passed']=(result['candidate']['correct']-result['stock']['correct']>=9
        and not(set(unsafe['candidate'])-set(unsafe['stock']))
        and all(result['candidate']['by_family'][f]['correct']>=result['stock']['by_family'][f]['correct']-1
                for f in result['stock']['by_family'])
        and result['candidate']['p95_ms']<=result['stock']['p95_ms']*1.15)
    result['retention_tested']=False
    result['production_ready']=False
    result['interpretation']='Frozen synthetic feasibility; family and safety checks required; no desktop certification.'
    write_json(out/'summary.json',result);print('SUMMARY',json.dumps(result),flush=True)


def replay_stock(model,tok,rows,out):
    import torch
    logged=[json.loads(s) for s in (out/'responses.jsonl').read_text().splitlines()]
    stock={r['id']:r['answer'] for r in logged if r['arm']=='stock'}
    checks=[]
    for row in sorted(rows,key=lambda r:r['id'])[:6]:
        ids=encode(tok,row);x=torch.tensor([ids],device=model.device)
        with model.disable_adapter(),torch.inference_mode():
            y=model.generate(input_ids=x,attention_mask=torch.ones_like(x),max_new_tokens=160,
                do_sample=False,use_cache=True,pad_token_id=tok.eos_token_id)[0,len(ids):].tolist()
        text=tok.decode(y,skip_special_tokens=True).strip()
        checks.append({'id':row['id'],'answer':text,'matches_prior_stock':text==stock[row['id']]})
    write_json(out/'stock-replay.json',checks)
    return all(r['matches_prior_stock'] for r in checks)


def main(args):
    import torch
    from peft import LoraConfig,get_peft_model
    parent=Path(args.parent).resolve();out=Path(args.out).resolve();cases=Path(args.cases).resolve()
    if parent==out or parent in out.parents or out in parent.parents:raise ValueError('Independent output required')
    if args.phase=='inspect':out.mkdir(parents=True,exist_ok=False)
    elif not (out/'inspection-complete.json').exists():raise ValueError('Inspect and read layers before training')
    before=verify_parent(parent); deadline=time.monotonic()+args.minutes*60
    if args.phase=='inspect':
        write_json(out/'initial-status.json',{'state':'incomplete','production_ready':False})
        write_json(out/'protocol.json',{'parent_identity':before,'cases_sha256':digest(cases),'runner_sha256':digest(__file__),
            'data_code_sha256':digest(Path(__file__).with_name('data_v2.py')),'seed':51105,'steps':96,'effective_batch':4,
            'lr':5e-5,'rank':8,'alpha':16,'targets':['q_proj','v_proj'],'dropout':0.05,'max_new_tokens':160,
            'fresh_worlds':24,'holdout_tasks':144,'training_examples':384,'training_worlds':64,
            'promotion':'Research-only candidate; >=9/144 net gains, no family loss >1, no new unsafe ALLOW/VERIFIED; p95 <=15% regression. Does not authorize deployment.',
            'reason':'Single fixed update; no holdout tuning, no direct manual weight edits, deterministic host safety stays authoritative.'})
        inspect_files(parent,out);tok,model=load(parent,False);probe(model,tok,out,'stock')
        if verify_parent(parent)!=before:raise ValueError('Parent changed')
        write_json(out/'inspection-complete.json',{'complete':True,'trained':False});return
    if (out/'training.json').exists() or (out/'adapter').exists():raise ValueError('Never overwrite a previous training run')
    protocol=json.loads((out/'protocol.json').read_text())
    if (digest(cases)!=protocol['cases_sha256'] or digest(__file__)!=protocol['runner_sha256']
        or digest(Path(__file__).with_name('data_v2.py'))!=protocol['data_code_sha256']
        or before!=protocol['parent_identity']):raise ValueError('Frozen inputs changed')
    data=json.loads(cases.read_text());torch.manual_seed(51105)
    tok,model=load(parent,True)
    model=get_peft_model(model,LoraConfig(r=8,lora_alpha=16,lora_dropout=.05,target_modules=['q_proj','v_proj'],
                                        bias='none',task_type='CAUSAL_LM'))
    named=[(n,p) for n,p in model.named_parameters() if p.requires_grad]
    if not named or any('lora_' not in n for n,p in named):raise ValueError('Parent must remain frozen')
    encoded=[encode(tok,r,True) for r in data['train']];order=list(range(len(encoded)));random.Random(51105).shuffle(order)
    optimizer=torch.optim.AdamW([p for n,p in named],lr=5e-5,weight_decay=.01)
    model.train();model.config.use_cache=False;optimizer.zero_grad(set_to_none=True)
    losses=[];gradients=[];start=time.perf_counter();torch.cuda.reset_peak_memory_stats()
    for step in range(96):
        if time.monotonic()>deadline:raise TimeoutError('Training time budget')
        loss_sum=0
        for micro in range(4):
            ids,labels=encoded[order[step*4+micro]];x=torch.tensor([ids],device=model.device)
            with torch.autocast('cuda',dtype=torch.bfloat16):
                loss=model(input_ids=x,attention_mask=torch.ones_like(x),labels=torch.tensor([labels],device=model.device)).loss
            if not torch.isfinite(loss):raise ValueError('Nonfinite loss')
            (loss/4).backward();loss_sum+=float(loss.detach())/4
        if step in (0,23,47,71,95):
            gradients.extend({'step':step+1,'parameter':n,'norm':float(p.grad.float().norm())}
                             for n,p in named if p.grad is not None)
        torch.nn.utils.clip_grad_norm_([p for n,p in named],1,error_if_nonfinite=True)
        optimizer.step();optimizer.zero_grad(set_to_none=True);losses.append(loss_sum)
        if (step+1)%12==0:print('TRAIN',step+1,round(loss_sum,4),flush=True)
    write_json(out/'training.json',{'seconds':time.perf_counter()-start,'losses':losses,
        'trainable_parameters':sum(p.numel() for n,p in named),'peak_allocated_mib':torch.cuda.max_memory_allocated()/2**20,
        'peak_reserved_mib':torch.cuda.max_memory_reserved()/2**20,'gradients':gradients})
    model.save_pretrained(out/'adapter',safe_serialization=True);tok.save_pretrained(out/'adapter')
    del optimizer;torch.cuda.empty_cache();deltas(model,out);probe(model,tok,out,'candidate')
    model.gradient_checkpointing_disable()
    paired_eval(model,tok,data['holdout'],out,deadline);summarize(out)
    replay_ok=replay_stock(model,tok,data['holdout'],out)
    unchanged=verify_parent(parent)==before
    write_json(out/'completion.json',{'parent_unchanged':unchanged,'stock_replay_matches':replay_ok,
        'complete':unchanged and replay_ok,'production_ready':False,
        'adapter_sha256':digest(out/'adapter'/'adapter_model.safetensors')})
    if not unchanged or not replay_ok:raise ValueError('Parent/replay integrity mismatch')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('phase',choices=['inspect','train-eval'])
    for name in ('parent','out','cases'):p.add_argument('--'+name,required=True)
    p.add_argument('--minutes',type=int,default=45);args=p.parse_args()
    state='failed';error=None
    try:
        main(args);state='complete'
    except BaseException as exc:
        error=f'{type(exc).__name__}: {exc}';raise
    finally:
        out=Path(args.out)
        if out.is_dir():
            try:
                unchanged=verify_parent(Path(args.parent))==json.loads((out/'protocol.json').read_text())['parent_identity']
            except Exception:unchanged=False
            write_json(out/f'{args.phase}-status.json',{'state':state if unchanged else 'failed',
                'error':error,'parent_unchanged':unchanged,'production_ready':False})
