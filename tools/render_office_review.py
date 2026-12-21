"""Render owned documents with installed Office, without terminating applications."""
from pathlib import Path
import json, sys
import win32com.client
import fitz
from PIL import Image, ImageOps, ImageDraw
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'.cache/office-review-20261222'
OUT.mkdir(parents=True,exist_ok=True)
results=[]
def preview(pdf):
    doc=fitz.open(pdf)
    thumbs=[]
    for i,p in enumerate(doc):
        pix=p.get_pixmap(matrix=fitz.Matrix(.65,.65),alpha=False)
        img=Image.frombytes('RGB',[pix.width,pix.height],pix.samples)
        img.thumbnail((400,440))
        tile=Image.new('RGB',(420,470),'#dddddd');tile.paste(img,((420-img.width)//2,22))
        ImageDraw.Draw(tile).text((10,450),f'{pdf.stem} p{i+1}',fill='black')
        thumbs.append(tile)
    for start in range(0,len(thumbs),12):
        batch=thumbs[start:start+12]
        sheet=Image.new('RGB',(420*3,470*((len(batch)+2)//3)),'white')
        for j,img in enumerate(batch):sheet.paste(img,((j%3)*420,(j//3)*470))
        sheet.save(OUT/f'{pdf.stem}-{start//12+1}.png')
    return len(doc)
if '--word' in sys.argv:
    app=win32com.client.DispatchEx('Word.Application');app.Visible=False;app.DisplayAlerts=0
    app.AutomationSecurity=3
    files=list((ROOT/'docs/submission').glob('0*.docx'))+[ROOT/'docs/planning/知阅启思-项目制作计划书.docx']
    for file in files:
        doc=app.Documents.Open(str(file),ReadOnly=True,AddToRecentFiles=False)
        dest=OUT/(file.stem+'.pdf')
        doc.ExportAsFixedFormat(str(dest),17);doc.Close(False)
        results.append({'file':str(file.relative_to(ROOT)),'pages':preview(dest),'renderer':'Microsoft Word'})
(OUT/'render-word.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(results,ensure_ascii=False))
