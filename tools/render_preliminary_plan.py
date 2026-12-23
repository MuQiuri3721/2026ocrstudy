"""Update native Word TOC, export the exact delivery PDF and produce previews."""
from pathlib import Path
import json, shutil
import win32com.client
import fitz
from PIL import Image, ImageDraw
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/preliminary';CACHE=ROOT/'.cache/preliminary-plan';CACHE.mkdir(exist_ok=True,parents=True)
NAME='知阅启思-初赛项目计划书'
app=win32com.client.DispatchEx('Word.Application');app.Visible=False;app.DisplayAlerts=0;app.AutomationSecurity=3
doc=app.Documents.Open(str(OUT/f'{NAME}.docx'),ReadOnly=False,AddToRecentFiles=False)
for style_id in [-20,-21]:
    s=doc.Styles(style_id);s.Font.Name='Times New Roman';s.Font.NameFarEast='宋体';s.Font.Size=12;s.Font.Color=0
    s.ParagraphFormat.SpaceAfter=6
doc.Fields.Update();doc.Repaginate()
for toc in doc.TablesOfContents:toc.Update()
doc.Repaginate()
for toc in doc.TablesOfContents:
    toc.UpdatePageNumbers();toc.Range.Font.Color=0
doc.RemovePersonalInformation=True
doc.BuiltInDocumentProperties('Author').Value=''
doc.BuiltInDocumentProperties('Last Author').Value=''
doc.Save()
pdf=OUT/f'{NAME}.pdf';doc.ExportAsFixedFormat(str(pdf),17,False,0,0,1,1,0,True,False,1,True,True,False)
doc.Close(False)
d=fitz.open(pdf);summary=[];tiles=[]
for i,page in enumerate(d):
    pix=page.get_pixmap(matrix=fitz.Matrix(1.25,1.25),alpha=False)
    pix.save(CACHE/f'page-{i+1:02}.png')
    text=page.get_text();summary.append({'page':i+1,'characters':len(text),'start':text[:100],'end':text[-100:]})
    img=Image.frombytes('RGB',[pix.width,pix.height],pix.samples);img.thumbnail((360,510))
    tile=Image.new('RGB',(380,540),'#dddddd');tile.paste(img,((380-img.width)//2,8));ImageDraw.Draw(tile).text((12,522),f'Page {i+1}',fill='black');tiles.append(tile)
for start in range(0,len(tiles),6):
    batch=tiles[start:start+6];sheet=Image.new('RGB',(1140,540*((len(batch)+2)//3)),'white')
    for j,t in enumerate(batch):sheet.paste(t,((j%3)*380,(j//3)*540))
    sheet.save(CACHE/f'contact-{start//6+1}.png')
(CACHE/'render.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'pages':len(d),'outline':d.get_toc(),'pdf':str(pdf)},ensure_ascii=False))
