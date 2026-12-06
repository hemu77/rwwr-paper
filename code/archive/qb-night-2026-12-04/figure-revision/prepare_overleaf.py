"""Export only anonymous, build-required files into this project’s noncolliding namespace."""
from pathlib import Path
import re, hashlib, json, shutil, zipfile
root=Path(__file__).resolve().parent
out=root/'overleaf'; sub=out/'rwwr-december'; sub.mkdir(parents=True,exist_ok=True)
namespace='rwwr-december/'
def fix(text):
    text=text.replace('revision-tables-closed/',namespace).replace('{figures/','{'+namespace)
    for name in ('related','parity-appendix.tex','postclose-appendix.tex','figure-exact.tex'):
        text=text.replace(r'\input{'+name+'}',r'\input{'+namespace+name+'}')
    return text.replace(r'\bibliography{refs}',r'\bibliography{rwwr-december/refs}')
paths={'main.tex':out/'rwwr-december.tex','acl.sty':out/'acl.sty','acl_natbib.bst':out/'acl_natbib.bst'}
for f in ('related.tex','refs.bib','parity-appendix.tex','postclose-appendix.tex','figure-exact.tex','checklist.md'):
    paths[f]=sub/f
for f in sorted((root/'revision-tables-closed').glob('*.tex')): paths[f.relative_to(root).as_posix()]=sub/f.name
for f in ('fig1.pdf','architecture.pdf','fig2_arms.pdf','fig3_views.pdf','fig4_exit.pdf','fig5_clusters.pdf','fig6_stack.pdf','fig7_publishers.pdf'): paths['figures/'+f]=sub/f
assert len(set(paths.values()))==len(paths)
for name,dest in paths.items():
    src=root/name
    if src.suffix=='.tex': dest.write_text(fix(src.read_text(encoding='utf-8')),encoding='utf-8',newline='\n')
    else: shutil.copyfile(src,dest)
def digest(f): return hashlib.sha256(f.read_bytes()).hexdigest()
manifest={dest.relative_to(out).as_posix():digest(dest) for dest in paths.values()}
(root/'overleaf-allowlist.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
with zipfile.ZipFile(root/'anonymous-december-source.zip','w',zipfile.ZIP_DEFLATED) as z:
    for dest in paths.values(): z.write(dest,dest.relative_to(out).as_posix())
print('Named project only;',len(manifest),'allowed files;',len(paths)-3,'files in isolated folder.')

