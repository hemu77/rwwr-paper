"""How often facts with numbers change or disappear between the two versions, over all sections compared (also identical ones)."""
import re,json,os,collections,statistics as st
src=open('select_sections.py').read();src=src[:src.index("if __name__=='__main__'")]
# keep every section that passes the length and table filters; do not require a change, do not rank
a="if not(90<=wa<=480 and 90<=wb<=480) or a[h]==b[h]:continue";assert a in src
src=src.replace(a,"if not(90<=wa<=480 and 90<=wb<=480):continue")
b="if ch+rm:out.append(";assert b in src;src=src.replace(b,"if 1:out.append(")
i=src.index("out.sort(key=lambda");j=src.index('\n',i);src=src[:i]+"return out"+src[j:]
exec(src)
from concurrent.futures import ThreadPoolExecutor
T=lambda P:set(re.findall(r'\d+(?:[.,]\d+)*',' '.join(P)))
ds=sorted(os.listdir(R))
with ThreadPoolExecutor(12) as ex:Z=list(ex.map(repo,ds))
rows=[]
for d,z in zip(ds,Z):
    for x in z:
        A,B=T(x['a']),T(x['b']);rows.append(dict(repo=d,fam=x['fam'],file=x['file'],head=x['head'],old=x['old'][1],new=x['new'][1],nums=len(A),lost=len(A-B),ch=x['ch'],rm=x['rm'],same=x['same'],identical=x['a']==x['b']))
json.dump(rows,open('rate.json','w'))
def rep(r,name):
    n=sum(x['nums'] for x in r);l=sum(x['lost'] for x in r);w=[x for x in r if x['nums']];it=sum(x['ch']+x['rm']+x['same'] for x in r)
    print(name,'repos',len({x['repo'] for x in r}),'sections',len(r),'identical',sum(x['identical'] for x in r),'with numbers',len(w),'lost>=1',sum(x['lost']>0 for x in w),'numbers',n,'lost',l,round(100*l/max(n,1),1),'| items ch',sum(x['ch'] for x in r),'rm',sum(x['rm'] for x in r),'same',sum(x['same'] for x in r))
rep(rows,'ALL')
for f in sorted({x['fam'] for x in rows}):rep([x for x in rows if x['fam']==f],f)
g=collections.defaultdict(lambda:[0,0])
for x in rows:g[x['repo']][0]+=x['lost'];g[x['repo']][1]+=x['nums']
s=sorted(a/b for a,b in g.values() if b>=5);print('repo share: n',len(s),'median',st.median(s),'quartiles',st.quantiles(s,n=4))
