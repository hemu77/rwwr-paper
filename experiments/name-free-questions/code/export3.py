"""Compact labels. Per pair and question: selection with the full list, selection with the short list (R right field, W wrong field, N none); then field-check bits."""
import json,sys,core3 as D
I1=json.load(open('items.json'));I2=json.load(open('items2.json'));J,L=D.jobs([('namefree',I1),('confirm',I2)])
for r in sys.argv[2:]:
    Q={}
    for l in open(f'{sys.argv[1]}/{r}.jsonl',encoding='utf8'):
        x=json.loads(l);assert x['id'] not in Q and x['stop']=='stop';Q[x['id']]=json.loads(x['raw'])['answer']
    assert set(Q)=={j['id'] for j in J};S={};K={};by={i['id']:i for i in I1+I2}
    for t,p,kind,k,z,j in L:
        if kind=='chk':K[p]=K.get(p,0)|(Q[j]=='YES')<<(2*k+z)
        else:S[p]=S.get(p,'')+('N' if Q[j]=='NONE' else 'R' if Q[j]==D.label(by[p],k) else 'W')
    print(r,'namefree',' '.join(S[i['id']] for i in I1));print(r,'confirm',' '.join(S[i['id']]+'%x'%K[i['id']] for i in I2))
print('END')
