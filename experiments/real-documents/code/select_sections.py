"""Finds, in each repository, sections of prose that exist at two dates and whose facts changed or disappeared. Rule fixed before reading any passage."""
import subprocess as sp,re,os,json,sys,difflib,collections
from concurrent.futures import ThreadPoolExecutor
R='clones/';FAM={}
for l in open('list.txt'):
    w=l.split()
    for x in w[1:]:FAM[x.replace('/','__')]=w[0]
def git(d,*a,inp=None,t=300):return sp.run(['git','-C',R+d,*a],input=inp,capture_output=True,timeout=t).stdout.decode('utf8','replace')
SKIP=re.compile(r'(change|release|news|history|licen[cs]e|contributors|authors|template|node_modules|vendor/|locale|i18n|transl|/(de|fr|es|ja|zh|pt|ru|ko|it|pl|cn|zh-cn|pt-br)/|archive|blog|_posts|/api/|generated|minutes|meeting|index\.|sidebar|toc\.|glossary|people|team|roster)',re.I)
def clean(s,ext):
    s=s.replace('\r','')
    if s.startswith('---\n'):
        i=s.find('\n---',4);s=s[i+4:] if i>0 else s
    if ext=='tex':
        s=re.sub(r'(?<!\\)%.*','',s);s=re.sub(r'\\(sub)*section\*?\{([^}]*)\}',lambda m:'\n\n# '+m[2]+'\n\n',s);s=re.sub(r'\\(item)\b','\n- ',s);s=re.sub(r'\\(begin|end)\{[^}]*\}(\[[^\]]*\])?','',s);s=re.sub(r'\\label\{[^}]*\}','',s);s=re.sub(r'\\[a-zA-Z]+\*?(\[[^\]]*\])?\{([^{}]*)\}',r'\2',s);s=re.sub(r'\\[,;~ ]',' ',s);s=s.replace('~',' ').replace('$','')
    s=re.sub(r'<!--.*?-->','',s,flags=re.S);s=re.sub(r'```.*?```','\n',s,flags=re.S)
    if ext in('rst',):
        s=re.sub(r'^(.+)\n([=\-~^"*#+`\'])\2{2,}\s*$',r'# \1',s,flags=re.M);s=re.sub(r'^([=\-~^"*#+`\'])\1{2,}\s*$','',s,flags=re.M);s=re.sub(r'^\.\. .*$','',s,flags=re.M);s=re.sub(r'^\s+:\w[\w-]*:.*$','',s,flags=re.M);s=re.sub(r':[\w:.-]+:`([^`<]*?)(\s*<[^`]*>)?`',r'\1',s);s=re.sub(r'`([^`<]+?)\s*<[^`]*>`__?',r'\1',s);s=s.replace('``','')
    if ext=='adoc':
        s=re.sub(r'^=+ (.*)$',r'# \1',s,flags=re.M);s=re.sub(r'(https?:\S+|link:\S+|xref:\S+?)\[([^\]]*)\]',r'\2',s);s=re.sub(r'^(\[.*\]|:.*:.*|image::.*|\|===|----|\.\.\.\.)$','',s,flags=re.M)
    s=re.sub(r'^(.+)\n(=|-)\2{2,}\s*$',r'# \1',s,flags=re.M)
    s=re.sub(r'!\[[^\]]*\]\([^)]*\)','',s);s=re.sub(r'\[([^\]]*)\]\([^)]*\)',r'\1',s);s=re.sub(r'\[([^\]]*)\]\[[^\]]*\]',r'\1',s);s=re.sub(r'<[^>\n]{1,300}>','',s);s=re.sub(r'\{[%{][^}]*[%}]\}(\{:[^}]*\})?','',s);s=re.sub(r'\{:[^}]*\}|\{#[^}]*\}','',s)
    s=re.sub(r'(\*\*|__|`)','',s);s=re.sub(r'(?<!\w)[*_](\S[^*_\n]*\S)[*_](?!\w)',r'\1',s);s=re.sub(r'^:::.*$|^!!!.*$|^\s*>\s?\[!.*$','',s,flags=re.M);s=re.sub(r'^\s*> ?','',s,flags=re.M);s=re.sub(r'&nbsp;',' ',s)
    return s
def sections(s):
    out=[];h='';b=[]
    for l in s.split('\n'):
        m=re.match(r'#{1,6}\s+(.*?)\s*#*$',l)
        if m:out.append((h,b));h=m[1].strip();b=[]
        else:b.append(l)
    out.append((h,b));r={}
    for h,b in out:
        P=[];cur=''
        for l in b+['']:
            t=re.sub(r'\s+',' ',l).strip()
            if not t or re.match(r'\s*([-*+]|\d+[.)]|[a-z][.)])\s',l) or t.startswith('|'):
                if cur:P.append(cur)
                cur=t if t and not re.fullmatch(r'[|\s:\-=+]+',t) else ''
            else:cur=(cur+' '+t).strip()
        if P and h and h not in r:r[h]=P
    return r
NUM=re.compile(r'\d')
def words(P):return sum(len(p.split()) for p in P)
def score(a,b):
    """a old, b new paragraphs"""
    A=[x for x in a if NUM.search(x)];B=[x for x in b if NUM.search(x)];sa,sb=set(a),set(b);ch=rm=0;same=sum(x in sb for x in A)
    jb=' '.join(b)
    for x in A:
        if x in sb:continue
        m=max(B or [''],key=lambda y:difflib.SequenceMatcher(None,x.split(),y.split()).ratio());q=difflib.SequenceMatcher(None,x.split(),m.split()).ratio() if m else 0
        nx,nm=set(re.findall(r'\d[\d.,]*',x)),set(re.findall(r'\d[\d.,]*',m))
        if q>.5 and nx!=nm:ch+=1
        elif q<=.35:rm+=1
    return ch,rm,same
def repo(d):
    try:
        L=git(d,'log','--format=@%H %cs','--name-only','--no-renames','--first-parent' if len(git(d,'rev-list','--count','HEAD'))>5 else '--no-merges');cnt=collections.Counter();c=None;when=collections.defaultdict(list)
        for l in L.split('\n'):
            if l.startswith('@'):c=l[1:].split(' ')
            elif l and re.search(r'\.(md|markdown|rst|mdx|adoc|tex|erb)$',l) and not SKIP.search('/'+l):when[l].append(c)
        live=set(git(d,'ls-tree','-r','--name-only','HEAD').split('\n'));C=[]
        for f,cs in when.items():
            if f not in live or len(cs)<3:continue
            new=cs[0];y=int(new[1][:4]);old=[x for x in cs if x[1]<=f'{y-2}{new[1][4:]}'] or [x for x in cs if x[1]<=f'{y-1}{new[1][4:]}']
            if not old:continue
            C.append((len(cs),f,old[0],new))
        C.sort(reverse=True);C=C[:25]
        if not C:return []
        q='\n'.join(f'{o[0]}:{f}\n{n[0]}:{f}' for _,f,o,n in C);S=git(d,'cat-file','--batch-check=%(objectname)',inp=q.encode()) if 0 else '\n'.join(git(d,'rev-parse',*x) for x in [q.split('\n')])
        S=S.split();
        if len(S)!=2*len(C):return []
        git(d,'-c','fetch.negotiationAlgorithm=noop','fetch','origin','--no-tags','--no-write-fetch-head','--filter=blob:none','--stdin',inp='\n'.join(set(S)).encode())
        out=[]
        for i,(n,f,o,w) in enumerate(C):
            ext=f.rsplit('.',1)[1].replace('markdown','md').replace('mdx','md').replace('erb','md');a,b=(sections(clean(git(d,'cat-file','blob',S[2*i+j]),ext)) for j in(0,1))
            for h in a:
                if h not in b:continue
                wa,wb=words(a[h]),words(b[h])
                if not(90<=wa<=480 and 90<=wb<=480) or a[h]==b[h]:continue
                if sum(p.startswith('|') for p in b[h])>4:continue
                ch,rm,same=score(a[h],b[h])
                if ch+rm:out.append(dict(repo=d,fam=FAM[d],file=f,head=h,old=o,new=w,a=a[h],b=b[h],ch=ch,rm=rm,same=same))
        out.sort(key=lambda x:-(3*(x['ch']>0)+3*(x['rm']>0)+min(x['ch'],2)+min(x['rm'],2)+(x['same']>0)));return out[:8]
    except Exception as e:print('ERR',d,repr(e)[:150]);return []
if __name__=='__main__':
    ds=sys.argv[1:] or sorted(os.listdir(R))
    with ThreadPoolExecutor(12) as ex:Z=list(ex.map(repo,ds))
    json.dump([x for z in Z for x in z],open('cand.json','w'));N=[(d,len(z),z[0]['ch'] if z else 0,z[0]['rm'] if z else 0) for d,z in zip(ds,Z)]
    print(sum(n>0 for _,n,_,_ in N),'repos with candidates;',sum(n for _,n,_,_ in N),'sections; both kinds',sum(c>0 and r>0 for _,_,c,r in N));print([d for d,n,_,_ in N if not n])
