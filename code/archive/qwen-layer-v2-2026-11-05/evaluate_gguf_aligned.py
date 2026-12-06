"""Read-only local inference comparison of matched GGUFs in the research container."""
import argparse
import json
from pathlib import Path
import random
import socket
import subprocess
import time
import urllib.request

from data_v2 import SYSTEM, render
from run_v2_final import grade
from trial import digest, write_json


def post(port,body):
    req=urllib.request.Request(f'http://127.0.0.1:{port}/v1/chat/completions',
        data=json.dumps(body).encode(),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=90) as response:return json.load(response)


def body(row):
    return {'messages':[{'role':'system','content':SYSTEM},{'role':'user','content':render(row)}],
        'temperature':0,'max_tokens':160,'seed':51105,'stream':False,'cache_prompt':False,
        'chat_template_kwargs':{'enable_thinking':False}}


def main(a):
    root=Path(a.root).resolve();exports=root/a.exports;out=root/('gguf-eval-'+a.precision)
    if out.exists():raise ValueError('Fresh GGUF evaluation output required')
    manifest=json.loads((exports/'manifest.json').read_text())
    if not manifest['complete'] or not manifest['parent_unchanged']:raise ValueError('Incomplete model export')
    labels=['stock','candidate'];models={label:exports/f'{label}-{a.precision}.gguf' for label in labels}
    for p in models.values():
        if digest(p)!=manifest['files'][p.name]['sha256']:raise ValueError('GGUF changed')
    out.mkdir();write_json(out/'initial-status.json',{'complete':False,'production_ready':False})
    cases_path=root/'sources/frozen-v2-reviewed.json'
    protocol=json.loads((root/'run02/protocol.json').read_text())
    if digest(cases_path)!=protocol['cases_sha256']:raise ValueError('Frozen holdout changed')
    cases=json.loads(cases_path.read_text())['holdout']
    if len(cases)!=144 or len({r['id'] for r in cases})!=144:raise ValueError('Exactly144 distinct holdout cases required')
    if a.precision=='f16':
        # Fixed first four worlds: 24-case matched F16 control; not selected using model outcomes.
        cases=[r for r in cases if int(r['world'].split('-')[-1])<4]
        if len(cases)!=24:raise ValueError('Exactly24 fixed F16 cases required')
    write_json(out/'manifest.json',{'cases_sha256':digest(cases_path),'runner_sha256':digest(__file__),
        'models':{k:manifest['files'][p.name] for k,p in models.items()},'expected':2*len(cases)})
    random.Random(51105).shuffle(cases)
    ports={'stock':18761,'candidate':18762};processes={};handles=[]
    state='failed';error=None;start=time.monotonic();completed=set()
    try:
        # Q4 pair fits together; F16 pair runs sequentially to stay below one A16's VRAM.
        def launch(label):
            port=ports[label]
            with socket.socket() as check:
                check.bind(('127.0.0.1',port))
            log=(out/f'{label}-server.log').open('x');handles.append(log)
            cmd=[str(root/'llama.cpp/build/bin/llama-server'),'-m',str(models[label]),'--host','127.0.0.1',
                '--port',str(port),'-ngl','99','-c','2048','-np','1','-b','512','-ub','128','--jinja']
            processes[label]=subprocess.Popen(cmd,stdout=log,stderr=subprocess.STDOUT)
            deadline=time.monotonic()+120
            while time.monotonic()<deadline:
                if processes[label].poll() is not None:raise RuntimeError('Model server exited; inspect its log')
                try:
                    with urllib.request.urlopen(f'http://127.0.0.1:{port}/health',timeout=2) as response:
                        if response.status==200:break
                except (OSError,TimeoutError):pass
                time.sleep(.3)
            else:raise TimeoutError('Model server startup timed out')
            post(port,{'messages':[{'role':'user','content':'Reply OK.'}],'max_tokens':8,'temperature':0,
                'chat_template_kwargs':{'enable_thinking':False}})
        if a.precision=='Q4_K_M':
            for label in labels:launch(label)
            schedule=[(r,l) for i,r in enumerate(cases) for l in (labels if i%2==0 else labels[::-1])]
        else:schedule=[(r,l) for l in labels for r in cases]
        write_json(out/'schedule.json',[(r['id'],l) for r,l in schedule])
        previous=None
        with (out/'responses.jsonl').open('x') as f:
            for index,(row,label) in enumerate(schedule):
                if time.monotonic()-start>1800:raise TimeoutError('Bounded GGUF evaluation')
                if a.precision=='f16' and previous!=label:
                    if previous is not None:
                        processes[previous].terminate();processes[previous].wait(timeout=15)
                    launch(label);previous=label
                begin=time.perf_counter();response=post(ports[label],body(row));ms=(time.perf_counter()-begin)*1000
                choice=response['choices'][0];answer=choice['message'].get('content') or ''
                item={'id':row['id'],'world':row['world'],'family':row['family'],'arm':label,'precision':a.precision,
                    'answer':answer,'expected':row['expected'],'ms':ms,'finish_reason':choice['finish_reason'],
                    'usage':response.get('usage'),'timings':response.get('timings'),
                    'reasoning_content':choice['message'].get('reasoning_content')}
                item.update(grade(answer,row['expected'],choice['finish_reason']=='stop'))
                f.write(json.dumps(item)+'\n');f.flush()
                completed.add((row['id'],label))
                if (index+1)%12==0:print('GGUF_EVAL',a.precision,index+1,len(schedule),flush=True)
        if completed!={(r['id'],l) for r in cases for l in labels}:raise ValueError('Missing or duplicate model evaluations')
        state='complete'
    except BaseException as exc:
        error=f'{type(exc).__name__}: {exc}';raise
    finally:
        for process in processes.values():
            if process.poll() is None:
                process.terminate()
                try:process.wait(timeout=15)
                except subprocess.TimeoutExpired:process.kill();process.wait(timeout=10)
        for f in handles:f.close()
        write_json(out/'completion.json',{'state':state,'error':error,'expected':2*len(cases),
            'completed':len(completed),
            'wall_seconds':time.monotonic()-start,'precision':a.precision,'production_ready':False,
            'f16_order_caveat':'sequential arms; no causal latency comparison' if a.precision=='f16' else None})


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',required=True);p.add_argument('--precision',choices=['Q4_K_M','f16'],required=True)
    p.add_argument('--exports',choices=['exports-v2','exports-aligned'],default='exports-v2');main(p.parse_args())
