"""Read-only checks on the source export; render the actual cloud PDF, not a reconstruction."""
from pathlib import Path
from zipfile import ZipFile
import difflib, json, hashlib, re, contextlib, subprocess, sys, shutil
from pypdf import PdfReader
from PIL import Image, ImageDraw
root=Path(__file__).resolve().parent
orig=root.parent/'acl_submission'
pdf=root/'Right-Words-Wrong-Record.pdf'
def sha(b): return hashlib.sha256(b).hexdigest()
def digest(f): return sha(f.read_bytes())
def block(path,name): return path.read_text(encoding='utf-8').split('\\begin{'+name+'}')[1].split('\\end{'+name+'}')[0]
assert block(root/'main.tex','abstract')==block(orig/'main.tex','abstract')
s=json.loads((root.parent/'stats.json').read_text(encoding='utf-8'))
assert digest(root.parent/'stats.json').startswith('c86864897caeca72')
names=['main.tex','related.tex','refs.bib','parity-appendix.tex','postclose-appendix.tex','checklist.md']
diff=''.join(''.join(difflib.unified_diff((orig/p).read_text(encoding='utf-8').splitlines(True),(root/p).read_text(encoding='utf-8').splitlines(True),fromfile='cleared/'+p,tofile='figure-edition/'+p)) for p in names)
(root/'reviewed-to-figures.diff').write_text(diff,encoding='utf-8')
base=(orig/'revision-tables-closed'/'NUMBER_SOURCES.md').read_text(encoding='utf-8')
ledger=(root/'figures/NUMBER_SOURCES.md').read_text(encoding='utf-8')
ledger=re.sub(r'^\| ([2-7]) \|',lambda m:'| '+str(int(m[1])+1)+' |',ledger,flags=re.M)
counts='\n'.join(f'| Publisher caption | {k} | {n} | stats.json | /freeze/by_source/{k} |' for k,n in s['freeze']['by_source'].items())
(root/'NUMBER_SOURCES.md').write_text(base+'\n\n## December figure edition — final printed figure numbers\n\nFigures 1 and 2 are schematics; the six data figures are numbered 3–8. Original ledger preserved above.\n\n'+ledger+'\n\n| Location | Publisher | Lineages | File | JSON pointer |\n|---|---|---:|---|---|\n'+counts+'\n',encoding='utf-8')
doc=PdfReader(pdf);pages=root/'overleaf-pages';pages.mkdir(exist_ok=True)
subprocess.run(['pdftoppm','-r','150','-png',str(pdf),str(pages/'page')],check=True)
contact=Image.new('RGB',(350*4,510*((len(doc.pages)+3)//4)),'#d6d6d6');draw=ImageDraw.Draw(contact)
texts=[p.extract_text() or '' for p in doc.pages]
assert len(doc.pages)==10 and 'Right Words, Wrong Record' in texts[0] and 'Anonymous ACL submission' in texts[0]
figs={i+1:re.findall(r'Figure\s+(\d+):',t) for i,t in enumerate(texts)}
assert sorted(int(v) for ls in figs.values() for v in ls)==list(range(1,9))
illegal=r'\bEDITH\b|\bHemu\b|Kilaru|D:[/\\]|C:[/\\]|\[\?\]|\?\?'
assert not any(re.search(illegal,t) for t in texts)
assert not doc.metadata.get('/Author')
files=sorted(pages.glob('page-*.png'),key=lambda p:int(p.stem.split('-')[-1]))
for i,p in enumerate(files):
    im=Image.open(p).convert('RGB');im.thumbnail((340,475)); x=(i%4)*350;y=(i//4)*510;contact.paste(im,(x+5,y+4));draw.text((x+9,y+482),str(i+1),fill='black')
contact.save(pages/'contact.jpg',quality=92)
fonts={}
def checkres(r):
    if not r:return
    r=r.get_object()
    for ref in (r.get('/Font') or {}).get_object().values() if r.get('/Font') else []:
        f=ref.get_object();name=str(f.get('/BaseFont'));desc=f.get('/DescendantFonts'); ds=desc[0].get_object() if desc else f;fd=ds.get('/FontDescriptor');embed=bool(fd and any(k in fd.get_object() for k in ['/FontFile','/FontFile2','/FontFile3']));fonts[name]=embed
    if r.get('/XObject'):
        for ref in r['/XObject'].values():
            xo=ref.get_object()
            if xo.get('/Resources'):checkres(xo['/Resources'])
for p in doc.pages:checkres(p.get('/Resources'))
assert fonts and all(fonts.values()), fonts
e={'pdf':digest(pdf),'cloud_source_entry':digest(root/'overleaf/rwwr-december.tex'),'stats':digest(root.parent/'stats.json'),'preserved':digest(orig/'main_reviewed_7d938059.pdf'),'abstract_equal':True,'pages':len(doc.pages),'conclusion_page':[i+1 for i,t in enumerate(texts) if re.search(r'\d\s+Conclusion',t)],'figure_pages':figs,'pdf_media_box':list(map(float,doc.pages[0].mediabox)),'font_resources':fonts,'cloud_engine':doc.metadata.get('/PTEX.Fullbanner'),'local_engine':'Tectonic/XeTeX (separate engine, not identical PDF build)','source_export':{}}
if len(sys.argv)>2:
    with ZipFile(sys.argv[1]) as before, ZipFile(sys.argv[2]) as after:
        old=set(before.namelist()); new=set(after.namelist()); allowed=json.loads((root/'overleaf-allowlist.json').read_text(encoding='utf-8'));assert all(before.read(n)==after.read(n) for n in old)
        assert new-old==set(allowed) or new-old==set(allowed)|{'rwwr-december/REVISION-NOTE.md'}, sorted(new-old-set(allowed))
        nl=[]
        for n in allowed:
            a=after.read(n);b=(root/'overleaf'/n).read_bytes()
            if a!=b:
                assert Path(n).suffix in {'.tex','.bib','.sty','.bst','.md'} and a.replace(b'\r\n',b'\n')==b.replace(b'\r\n',b'\n'),n
                nl.append(n)
        e['source_export']={'original_files_unchanged':len(old),'new_files':len(new-old),'normalized_line_endings_only':nl}
(root/'verification.json').write_text(json.dumps(e,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in e.items() if k!='font_resources'},indent=1),len(fonts),'embedded fonts')

