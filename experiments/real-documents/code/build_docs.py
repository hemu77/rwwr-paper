"""Rebuilds docs.json from public Git histories. python build_docs.py CLONE_DIR"""
import subprocess as sp,re,os,json,sys,hashlib
from concurrent.futures import ThreadPoolExecutor
R=sys.argv[1]+'/';os.makedirs(R,exist_ok=True)
def git(d,*a):return sp.run(['git','-C',R+d,*a],capture_output=True,timeout=300).stdout.decode('utf8','replace')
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

KS={'c':'changed','k':'kept','w':'new','r':'removed','n':'never'};D=[]
for l in open('spec.tsv',encoding='utf8').read().split('\n'):
    w=l.split('\t')
    if w[0]=='D':
        _,id,repo,fam,file,head,c0,c1,d0,d1=w;D.append(dict(id=id,publisher=repo.split('/')[0],repo=repo,family=fam,file=file,heading=head,commits=[c0,c1],dates=[d0,d1],archived=None,current=None,flip=int(hashlib.sha256(('order'+id).encode()).hexdigest(),16)&1,questions=[]))
    elif w[0]=='Q':
        q=dict(k=f"{D[-1]['id']}-{len(D[-1]['questions'])}",kind=KS[w[1]],q=w[2])
        if w[3]:q['gold']=w[3]
        if w[4]:q['old']=w[4]
        if w[5]:q['printed_now']=int(w[5])
        D[-1]['questions'].append(q)
def one(d):
    n=d['repo'].replace('/','__')
    if not os.path.isdir(R+n):
        sp.run(['git','init','-q','--bare',R+n]);git(n,'remote','add','origin','https://github.com/'+d['repo']+'.git');git(n,'config','remote.origin.promisor','true');git(n,'config','remote.origin.partialclonefilter','blob:none')
        for c in d['commits']:git(n,'fetch','-q','--depth','1','--filter=blob:none','origin',c)
    ext=d['file'].rsplit('.',1)[1].replace('markdown','md').replace('mdx','md').replace('erb','md')
    d['archived'],d['current']=(sections(clean(git(n,'show',c+':'+d['file']),ext)).get(d['heading']) for c in d['commits'])
    return d['id'] if not(d['archived'] and d['current']) else None
with ThreadPoolExecutor(8) as ex:print('missing',[x for x in ex.map(one,D) if x])
json.dump(D,open('docs.json','w'),ensure_ascii=False,indent=1)
