"""Generate Word companions from the authoritative submission text; no PPT editing."""
from pathlib import Path
import json, re, subprocess, shutil
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]
PLANNING = ROOT / 'docs/planning'
PANDOC = str(ROOT / '.cache/office-tools/pypandoc/files/pandoc.exe')

def reference():
    doc=Document()
    sec=doc.sections[0]
    sec.page_width=Cm(21);sec.page_height=Cm(29.7)
    sec.left_margin=sec.right_margin=Cm(2.3)
    sec.top_margin=sec.bottom_margin=Cm(2.2)
    for name in ['Normal','Title','Heading 1','Heading 2','Heading 3','Caption']:
        style=doc.styles[name]; style.font.name='宋体';style.font.color.rgb=RGBColor(0,0,0)
        style.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'),'宋体')
        style.font.size=Pt(11 if name=='Normal' else 15 if name=='Title' else 12)
        style.paragraph_format.space_after=Pt(7)
        style.paragraph_format.line_spacing=1.15
    p=sec.footer.paragraphs[0];p.alignment=2
    fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'PAGE');p._p.append(fld)
    out=ROOT/'.cache/office-reference.docx';doc.save(out);return out

def set_row_no_split(row):
    trpr=row._tr.get_or_add_trPr()
    if trpr.find(qn('w:cantSplit')) is not None:return
    cant=OxmlElement('w:cantSplit')
    later={qn('w:trHeight'),qn('w:tblHeader'),qn('w:tblCellSpacing'),qn('w:jc'),qn('w:hidden'),qn('w:ins'),qn('w:del'),qn('w:trPrChange')}
    for idx,child in enumerate(list(trpr)):
        if child.tag in later:
            trpr.insert(idx,cant)
            return
    trpr.append(cant)

def stabilize_layout(doc):
    """Keep captions, headers, figures and their content on the same page."""
    for p in doc.paragraphs:
        if p.style is not None and p.style.name.startswith('Heading'):
            p.paragraph_format.keep_with_next=True
        nxt=p._p.getnext()
        if nxt is not None and nxt.tag==qn('w:tbl'):
            p.paragraph_format.keep_with_next=True
        if p._p.findall('.//'+qn('w:drawing')):
            p.paragraph_format.keep_with_next=True
    for table in doc.tables:
        header=table.rows[0]._tr
        trpr=header.get_or_add_trPr()
        if trpr.find(qn('w:tblHeader')) is None:
            trpr.append(OxmlElement('w:tblHeader'))
        for cell in table.rows[0].cells:
            for para in cell.paragraphs:
                para.paragraph_format.keep_with_next=True
        for row in table.rows:
            set_row_no_split(row)

def convert_words():
    ref=reference()
    sub=ROOT/'docs/submission'
    for f in sorted(sub.glob('0*.tex')):
        source=f.read_text(encoding='utf-8')
        # Pandoc does not understand tabularx's custom Y column type. Normalize
        # its column specification while keeping every original cell and caption.
        while r'\begin{tabularx}' in source:
            start=source.index(r'\begin{tabularx}')
            pos=start+len(r'\begin{tabularx}')
            def group(pos):
                while source[pos].isspace():pos+=1
                begin=pos;depth=1;pos+=1
                while depth:
                    if source[pos]=='{':depth+=1
                    elif source[pos]=='}':depth-=1
                    pos+=1
                return source[begin+1:pos-1],pos
            _,pos=group(pos)
            spec,pos=group(pos)
            spec=re.sub(r'[@><!]\{[^{}]*\}','',spec)
            spec=re.sub(r'[pmb]\{[^{}]*\}','l',spec)
            count=len(re.findall(r'[lcrXY]',spec))
            if not count:raise ValueError('Cannot parse table columns: '+spec)
            source=source[:start]+r'\begin{longtable}{'+'l'*count+'}'+source[pos:]
        source=source.replace(r'\end{tabularx}',r'\end{longtable}')
        # Render TikZ as actual diagrams; never leak its program text into Word.
        import fitz
        def diagram(match):
            folder=ROOT/'.cache/word-diagrams'/f.stem
            folder.mkdir(parents=True,exist_ok=True)
            index=len(list(folder.glob('*.tex')))+1
            tex=folder/f'diagram-{index}.tex'
            preamble=r'''\documentclass[tikz,border=6pt]{standalone}
\usepackage[UTF8]{ctex}
\usepackage{amsmath,graphicx}
\usetikzlibrary{arrows.meta,positioning,shapes.geometric,calc}
\definecolor{ink}{HTML}{000000}
\definecolor{accent}{HTML}{000000}
\definecolor{muted}{HTML}{555555}
\definecolor{line}{HTML}{B8B8B8}
\definecolor{soft}{HTML}{F5F5F5}
\setlength{\textwidth}{16cm}
\begin{document}
'''
            tex.write_text(preamble+match.group()+r'\end{document}',encoding='utf-8')
            result=subprocess.run(['xelatex','-halt-on-error','-interaction=nonstopmode',tex.name],cwd=folder,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
            if result.returncode:raise RuntimeError(result.stdout.decode('utf-8',errors='replace')[-2500:])
            pdf=fitz.open(tex.with_suffix('.pdf'))
            png=tex.with_suffix('.png');pdf[0].get_pixmap(matrix=fitz.Matrix(2,2),alpha=False).save(png)
            return r'\includegraphics[width=\textwidth]{'+png.as_posix()+'}'
        source=re.sub(r'\\begin\{tikzpicture\}.*?\\end\{tikzpicture\}',diagram,source,flags=re.S)
        source=re.sub(r'\\input\{style.tex\}|\\tocpage','',source)
        source=re.sub(r'\\submissioncover\{([^}]+)\}\{([^}]+)\}\{([^}]+)\}',r'\\section*{知阅启思 · \1}\n\2\n',source)
        data=sub/'verification-data.tex'
        if data.exists():
            macros={}
            raw=data.read_text(encoding='utf-8')
            for match in re.finditer(r'\\newcommand\{\\(\w+)\}\{',raw):
                depth=1;end=match.end()
                while depth and end<len(raw):
                    if raw[end]=='{':depth+=1
                    elif raw[end]=='}':depth-=1
                    end+=1
                macros[match.group(1)]=raw[match.end():end-1]
            for key in sorted(macros,key=len,reverse=True):
                source=re.sub(r'\\'+key+r'(?:\{\})?(?![A-Za-z])',lambda _:macros[key],source)
        def path_text(match):
            value=match.group(1)
            for a,b in (('&',r'\&'),('%',r'\%'),('$',r'\$'),('#',r'\#'),('_',r'\_'),('{',r'\{'),('}',r'\}'),('~',r'\textasciitilde{}'),('^',r'\textasciicircum{}')):
                value=value.replace(a,b)
            return r'\texttt{'+value+'}'
        source=re.sub(r'\\path\{([^{}]*)\}',path_text,source)
        temp=ROOT/'.cache'/('office-'+f.name);temp.write_text(source,encoding='utf-8')
        subprocess.run([PANDOC,'-f','latex',str(temp),'-t','docx','--reference-doc='+str(ref),'-o',str(f.with_suffix('.docx'))],check=True,cwd=sub)
        doc=Document(f.with_suffix('.docx'))
        for table in doc.tables:
            table.autofit=True
            if not len(table.columns):
                n=max((len(r._tr.tc_lst) for r in table.rows),default=1)
                for _ in range(n):
                    col=OxmlElement('w:gridCol');col.set(qn('w:w'),str(int(9300/n)))
                    table._tbl.tblGrid.append(col)
            for col in table.columns:col.width=Cm(16.4/len(table.columns))
            for row in table.rows:
                for cell in row.cells:
                    cell.width=Cm(16.4/len(table.columns))
                    for para in cell.paragraphs:
                        for run in para.runs:run.font.size=Pt(9)
        stabilize_layout(doc)
        doc.save(f.with_suffix('.docx'))
        if f.name.startswith('01-'):
            md=PLANNING/'知阅启思-项目制作计划书.md'
            subprocess.run([PANDOC,'-f','latex',str(temp),'-t','gfm','--wrap=none','-o',str(md)],check=True,cwd=sub)
            shutil.copy2(f.with_suffix('.docx'),PLANNING/'知阅启思-项目制作计划书.docx')
    for name in ['知阅启思-项目制作计划书.md','知阅启思-项目制作计划书.docx']:
        shutil.copy2(PLANNING/name,ROOT.parent/name)

if __name__=='__main__':
    import sys
    if '--words' in sys.argv: convert_words()
