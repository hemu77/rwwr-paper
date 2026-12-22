import json,hashlib,run,core3
from concurrent.futures import ThreadPoolExecutor
w=open('FREEZE3.sha256').read().split()
for h,f in zip(w[::2],w[1::2]):assert hashlib.sha256(open(f,'rb').read()).hexdigest()==h,f
import os;os.makedirs('raw3',exist_ok=True)
run.J=core3.jobs([('namefree',json.load(open('items.json'))),('confirm',json.load(open('items2.json')))])[0];run.DJ=[];run.OUT='raw3'
with ThreadPoolExecutor(2) as ex:
    for q in [ex.submit(run.lane,g,x) for g,x in enumerate([('qwen3-14b',),('qwen3-4b','qwen3-8b','ministral3-3b-instruct')])]:q.result()
print('ALL_DONE3',flush=True)
