"""Check PDF exports against inspected PNGs, without browser automation."""
from pathlib import Path
import json
import numpy as np
from PIL import Image
import pypdfium2

root=Path(__file__).resolve().parent
names=('01-routing-confusion','02-paired-latency','03-ocr-error-atlas','04-resource-trace')
qa=root/'analysis'/'pdf-qa'
qa.mkdir(exist_ok=True)
results=[]
for name in names:
    doc=pypdfium2.PdfDocument(root/'figures'/(name+'.pdf'))
    try:
        assert len(doc)==1
        page=doc[0]
        try:
            bitmap=page.render(scale=240/72)
            try:
                rendered=bitmap.to_pil().convert('RGB')
            finally:
                bitmap.close()
        finally:
            page.close()
    finally:
        doc.close()
    with Image.open(root/'figures'/(name+'.png')) as source:
        original=source.convert('RGB')
    assert max(abs(a-b) for a,b in zip(original.size,rendered.size))<=1
    if rendered.size!=original.size:
        rendered=rendered.crop((0,0,*original.size))
    error=float(np.abs(np.array(original,dtype=float)-np.array(rendered,dtype=float)).mean())
    assert error<5, (name,error)
    rendered.save(qa/(name+'.png'))
    results.append(dict(figure=name,pages=1,pixels=rendered.size,mean_absolute_channel_error=error))
sheet=Image.new('RGB',(1500,1220),'#E6EBEF')
for i,name in enumerate(names):
    with Image.open(qa/(name+'.png')) as im:
        tile=im.copy()
    tile.thumbnail((730,590))
    sheet.paste(tile,(10+(i%2)*750,10+(i//2)*610))
sheet.save(qa/'contact-sheet.png')
(qa/'verification.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
print(json.dumps(results,indent=2))
