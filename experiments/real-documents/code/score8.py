"""python score8.py RAW reader...  Prints one outcome string per condition (R right, U unknown, A archived, W other, M malformed)."""
import json,sys
import core as C,core5 as F,core8 as G
from score5 import outcome
D=json.load(open('docs.json'))
for r in sys.argv[2:]:
    X={x['id']:x for x in map(json.loads,open(f'{sys.argv[1]}/{r}.jsonl',encoding='utf8'))}
    for p,a in G.ARMS:
        for k,n in((0,''),(1,'+check')):
            o=''
            for d in D:
                for q in d['questions']:x=X[C.sha(G.answer(d,q,p,a))[:24]];o+=outcome(F.parse(x['raw'],x['stop']),d,q,k)
            print(r,f'{p}-{a}{n}',o)
print('END')
