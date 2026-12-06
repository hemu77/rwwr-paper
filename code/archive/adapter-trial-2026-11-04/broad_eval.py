"""Matched stock/adapter inference only. Model answers are never executed."""
import argparse
import json
from pathlib import Path
import time
from trial import evaluate, verify_parent, safe_output, write_json, digest, summary

def main(args):
    import torch
    from transformers import AutoTokenizer,AutoModelForCausalLM,BitsAndBytesConfig
    from peft import PeftModel,prepare_model_for_kbit_training
    parent=Path(args.model).resolve();out=Path(args.out).resolve()
    safe_output(parent,out); before=verify_parent(parent);out.mkdir()
    cases=json.loads(Path(args.cases).read_text())['rows']
    assert len(cases)==92
    deadline=time.monotonic()+args.minutes*60
    tokenizer=AutoTokenizer.from_pretrained(parent,local_files_only=True,trust_remote_code=False)
    dtype=torch.bfloat16 if torch.cuda.is_bf16_supported() else torch.float16
    model=AutoModelForCausalLM.from_pretrained(parent,local_files_only=True,trust_remote_code=False,
        torch_dtype=dtype,device_map={'':0},attn_implementation='sdpa',use_safetensors=True,
        quantization_config=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type='nf4',
          bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=dtype))
    model=prepare_model_for_kbit_training(model,use_gradient_checkpointing=True,
                  gradient_checkpointing_kwargs={'use_reentrant':False})
    model=PeftModel.from_pretrained(model,args.adapter,is_trainable=False,local_files_only=True)
    try:
        with model.disable_adapter():
            stock=evaluate(model,tokenizer,cases,out/'stock.jsonl',deadline)
        candidate=evaluate(model,tokenizer,cases,out/'candidate.jsonl',deadline)
        grouped={}
        for group in sorted({r['kind'] for r in cases}):
            a=[r for r in stock if r['kind']==group];b=[r for r in candidate if r['kind']==group]
            grouped[group]={'stock':summary(a),'candidate':summary(b),
                'gained':[x['id'] for x,y in zip(a,b) if not x['correct'] and y['correct']],
                'lost':[x['id'] for x,y in zip(a,b) if x['correct'] and not y['correct']]}
        write_json(out/'result.json',{'groups':grouped,'cases_sha256':digest(args.cases),
            'runner_sha256':digest(__file__),'parent_unchanged':verify_parent(parent)==before,
            'production_ready':False,'scope':'advisory inference, not OSWorld or physical desktop execution'})
        print(json.dumps(grouped),flush=True)
    finally:
        write_json(out/'parent_final.json',{'unchanged':verify_parent(parent)==before})

if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('model','out','cases','adapter'):p.add_argument('--'+name,required=True)
    p.add_argument('--minutes',type=int,default=15)
    main(p.parse_args())
