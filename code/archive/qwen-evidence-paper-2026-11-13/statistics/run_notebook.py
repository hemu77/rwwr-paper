from pathlib import Path
import re,base64,hashlib,html,sys,zipfile,importlib.metadata
import nbformat,markdown
from nbclient import NotebookClient
from PIL import Image,ImageOps,ImageDraw
here=Path(__file__).resolve().parent
target=here/'EDITH-statistical-analysis.ipynb'
n=nbformat.read(target,4)
parts=re.split(r'^# %%( md)?\s*\n',(here/'analysis_cells.py').read_text(encoding='utf8'),flags=re.M)
n.cells=[(nbformat.v4.new_markdown_cell if flag else nbformat.v4.new_code_cell)(body.strip()) for flag,body in zip(parts[1::2],parts[2::2])]
n.metadata.kernelspec={'display_name':'Python 3','name':'python3','language':'python'}
nbformat.validate(n)
NotebookClient(n,kernel_name='python3',timeout=70,resources={'metadata':{'path':str(here)}}).execute()
nbformat.validate(n);codes=[c for c in n.cells if c.cell_type=='code'];assert all(c.execution_count==i+1 for i,c in enumerate(codes))
images=[o for c in codes for o in c.outputs if 'image/png' in o.get('data',{})]
assert len(images)==10 and not any(o.output_type=='error' for c in codes for o in c.outputs)
nbformat.write(n,target)
page=['<!DOCTYPE html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>EDITH | Statistical companion</title><style>body{max-width:900px;margin:36px auto;padding:0 20px 40px;font:16px/1.55 system-ui;color:#182c36}h1{font:700 34px/1.15 Georgia}h2{margin-top:3rem}pre{overflow:auto;background:#f5f6f5;padding:12px;font-size:13px}img{width:100%;height:auto}table{border-collapse:collapse;font-size:14px}td,th{padding:4px 10px;text-align:right;border-bottom:1px solid #ddd}details{margin:12px 0}a{color:#00685e}</style><main>']
heading='Statistical companion'
for c in n.cells:
    if c.cell_type=='markdown':
        page.append(markdown.markdown(c.source,extensions=['tables']));heading=next((s.lstrip('# ') for s in c.source.splitlines() if s.startswith('#')),heading)
    else:
        page.append('<details><summary>Python calculation</summary><pre>'+html.escape(c.source)+'</pre></details>')
        for o in c.outputs:
            if o.output_type=='stream':page.append('<pre>'+html.escape(o.text)+'</pre>')
            elif 'image/png' in o.get('data',{}):page.append('<img alt="'+html.escape(heading,quote=True)+'" src="data:image/png;base64,'+o.data['image/png']+'">')
            elif 'text/html' in o.get('data',{}):page.append(o.data['text/html'])
(here/'all-plots.html').write_text('\n'.join(page)+'</main></html>',encoding='utf8')
pictures=sorted((here/'plots').glob('*.png'));assert len(pictures)==9
for j in range(0,9,3):
    tile=Image.new('RGB',(870,325*3),'white')
    for i,path in enumerate(pictures[j:j+3]):
        with Image.open(path) as img:
            img.thumbnail((850,312));tile.paste(img,((870-img.width)//2,i*325))
    tile.save(here/f'gallery-{j//3+1}.png')
requirements=['numpy','pandas','matplotlib','Pillow','ipython','ipykernel','nbclient','nbformat','Markdown','jinja2']
(here/'requirements.txt').write_text('\n'.join(k+'=='+importlib.metadata.version(k) for k in requirements)+'\n')
print(f'Executed {len(codes)} code cells, {len(images)} inline images; nine new plots. HTML generated.')
