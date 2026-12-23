import json,re,difflib,collections
C=json.load(open('cand.json'));by=collections.OrderedDict()
def good(x):
    t=' '.join(x['b']+x['a']);P=x['b']
    prose=sum(len(p.split()) for p in P if len(p.split())>=8)/max(1,sum(len(p.split()) for p in P))
    return prose>.7 and '|' not in t and t.count('http')<5 and max(len(w) for w in t.split())<70 and '{{' not in t and '::' not in t
for x in C:
    if not good(x):continue
    o=x['repo'].split('__')[0];w=sum(len(p.split()) for p in x['b']+x['a'])
    nt=lambda P:{q.strip('.,:;') for q in re.findall(r'(?<![\w/.-])\d[\d.,:]*',' '.join(P))}
    lost=nt(x['a'])-nt(x['b']);gain=nt(x['b'])-nt(x['a']);same=nt(x['a'])&nt(x['b'])
    sm=difflib.SequenceMatcher(None,' '.join(x['a']).split(),' '.join(x['b']).split(),autojunk=False);dl=max([i2-i1 for t,i1,i2,_,_ in sm.get_opcodes() if t=='delete']+[0])
    if not lost:continue
    s=4*bool(gain)+2*min(len(lost),3)+min(len(gain),2)+2*(dl>=10)+(len(same)>0)-abs(w-380)/250
    if o not in by or s>by[o][0]:by[o]=(s,x)
S=[v[1] for v in by.values()];S.sort(key=lambda x:(x['fam'],x['repo']))
for i,x in enumerate(S):x['id']=f'd{i:03d}'
json.dump(S,open('sel.json','w'));print(len(S),collections.Counter(x['fam'] for x in S))
def show(x):
    a,b=x['a'],x['b'];sb=set(b);sa=set(a);used=set()
    print(f"\n### {x['id']} {x['repo'].split('__')[1]} | {x['head'][:60]} | {x['old'][1][:4]}>{x['new'][1][:4]}")
    O=[p for p in a if p not in sb]
    for p in b:
        if p in sa:print(p);continue
        m=max(O,key=lambda y:difflib.SequenceMatcher(None,y.split(),p.split()).ratio(),default='');r=difflib.SequenceMatcher(None,m.split(),p.split()).ratio() if m else 0
        if r<.5 or m in used:print('{+}'+p);continue
        used.add(m);A,B=m.split(),p.split();t=''
        for k,i1,i2,j1,j2 in difflib.SequenceMatcher(None,A,B,autojunk=False).get_opcodes():
            t+=(' '.join(B[j1:j2])+' ') if k=='equal' else ('[-'+' '.join(A[i1:i2])+'-]' if i2>i1 else '')+('{+'+' '.join(B[j1:j2])+'+} ' if j2>j1 else ' ')
        print(t)
    for p in O:
        if p not in used:print('GONE: '+p)
import sys
if len(sys.argv)>2:
    for x in S[int(sys.argv[1]):int(sys.argv[2])]:show(x)
