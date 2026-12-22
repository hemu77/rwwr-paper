import json,hashlib,run,core4
from concurrent.futures import ThreadPoolExecutor
w=open('FREEZE4.sha256').read().split()
for h,f in zip(w[::2],w[1::2]):assert hashlib.sha256(open(f,'rb').read()).hexdigest()==h,f
import os;os.makedirs('raw4',exist_ok=True)
run.J=core4.jobs(json.load(open('items2.json')))[0];run.DJ=[];run.OUT='raw4'
with ThreadPoolExecutor(2) as ex:
    for q in [ex.submit(run.lane,g,x) for g,x in enumerate([('qwen3-14b',),('qwen3-4b','qwen3-8b','ministral3-3b-instruct')])]:q.result()
print('ALL_DONE4',flush=True)
