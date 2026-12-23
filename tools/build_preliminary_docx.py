"""Generate companion DOCX from the single Markdown source and 300-DPI figures, then update TOC via Word COM."""
from __future__ import annotations
import re
import shutil
import subprocess
import sys
from pathlib import Path
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_SECTION_START
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]
PRELIM_DIR = ROOT / "docs" / "preliminary"
MD_PATH = PRELIM_DIR / "知阅启思-初赛项目计划书.md"
OUT_DOCX = PRELIM_DIR / "知阅启思-初赛项目计划书.docx"
ROOT_COPY_DOCX = ROOT.parent / "知阅启思-初赛项目计划书.docx"


def set_run_font(run, east_asia="宋体", ascii_font="Times New Roman", size_pt=12, bold=False, color=RGBColor(0x11, 0x18, 0x27)):
    run.font.name = ascii_font
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    rFonts = rPr.find(qn("w:rFonts"))
    if rFonts is None:
        rFonts = OxmlElement("w:rFonts")
        rPr.append(rFonts)
    rFonts.set(qn("w:eastAsia"), east_asia)
    rFonts.set(qn("w:ascii"), ascii_font)
    rFonts.set(qn("w:hAnsi"), ascii_font)


def add_inline_runs(para, text: str, size_pt=12, base_bold=False, east_asia="宋体"):
    # Clean display of inline markdown: **bold**, `code`, $math$
    tok_re = re.compile(r"(\*\*[^*\n]+\*\*|`[^`]+`|\$[^$\n]+\$)")
    pos = 0
    for m in tok_re.finditer(text):
        if m.start() > pos:
            r = para.add_run(text[pos:m.start()])
            set_run_font(r, east_asia=east_asia, size_pt=size_pt, bold=base_bold)
        tok = m.group(0)
        if tok.startswith("**"):
            r = para.add_run(tok[2:-2])
            set_run_font(r, east_asia=east_asia, size_pt=size_pt, bold=True)
        elif tok.startswith("`"):
            r = para.add_run(tok[1:-1])
            set_run_font(r, east_asia="宋体", ascii_font="Consolas", size_pt=max(9.5, size_pt - 1.5), bold=base_bold)
        elif tok.startswith("$"):
            expr = tok[1:-1]
            expr = (expr.replace(r"\cos", "cos").replace(r"\phi", "φ").replace(r"\tau", "τ")
                    .replace(r"\ge", "≥").replace(r"\le", "≤").replace(r"\cdot", "·")
                    .replace(r"\hat{m}_k", "m̂_k").replace(r"\mathrm{ECE}", "ECE")
                    .replace(r"\bigl(", "(").replace(r"\bigr)", ")"))
            r = para.add_run(expr)
            set_run_font(r, east_asia=east_asia, ascii_font="Times New Roman", size_pt=size_pt, bold=base_bold)
        pos = m.end()
    if pos < len(text):
        r = para.add_run(text[pos:])
        set_run_font(r, east_asia=east_asia, size_pt=size_pt, bold=base_bold)


def set_cell_margins(cell, top=55, bottom=55, left=70, right=70):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_cell_shading(cell, fill_hex: str):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill_hex)
    tcPr.append(shd)


def add_page_number_field(para):
    r1 = OxmlElement("w:r")
    fc1 = OxmlElement("w:fldChar")
    fc1.set(qn("w:fldCharType"), "begin")
    r1.append(fc1)
    r2 = OxmlElement("w:r")
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = " PAGE "
    r2.append(it)
    r3 = OxmlElement("w:r")
    fc2 = OxmlElement("w:fldChar")
    fc2.set(qn("w:fldCharType"), "separate")
    r3.append(fc2)
    r4 = OxmlElement("w:r")
    fc3 = OxmlElement("w:fldChar")
    fc3.set(qn("w:fldCharType"), "end")
    r4.append(fc3)
    for node in (r1, r2, r3, r4):
        para._p.append(node)


def build_docx():
    doc = Document()
    sec0 = doc.sections[0]
    sec0.page_width = Cm(21.0)
    sec0.page_height = Cm(29.7)
    sec0.top_margin = sec0.bottom_margin = Cm(2.5)
    sec0.left_margin = sec0.right_margin = Cm(2.5)
    sec0.header_distance = Cm(1.4)
    sec0.footer_distance = Cm(1.2)

    doc.core_properties.title = "知阅启思——多模态课程文档智能研学平台 项目计划书"
    doc.core_properties.subject = "第二十届全国大学生软件创新大赛 区域赛初赛"
    doc.core_properties.author = ""
    doc.core_properties.last_modified_by = ""

    # Styles
    for sname in ("Normal", "Heading 1", "Heading 2", "Heading 3"):
        st = doc.styles[sname]
        st.font.name = "Times New Roman"
        st.font.color.rgb = RGBColor(0x11, 0x18, 0x27)
        st.element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), "黑体" if sname == "Heading 1" else "宋体")
        pf = st.paragraph_format
        pf.line_spacing = 1.32
        pf.space_after = Pt(4)
        if sname == "Normal":
            st.font.size = Pt(12)
            pf.first_line_indent = Pt(24)
        elif sname == "Heading 1":
            st.font.size = Pt(16)
            st.font.bold = True
            pf.first_line_indent = Pt(0)
            pf.space_before = Pt(14)
            pf.space_after = Pt(7)
            pf.keep_with_next = True
        elif sname == "Heading 2":
            st.font.size = Pt(14)
            st.font.bold = True
            pf.first_line_indent = Pt(0)
            pf.space_before = Pt(10)
            pf.space_after = Pt(5)
            pf.keep_with_next = True
        elif sname == "Heading 3":
            st.font.size = Pt(12)
            st.font.bold = True
            pf.first_line_indent = Pt(0)
            pf.space_before = Pt(7)
            pf.space_after = Pt(4)
            pf.keep_with_next = True

    # Cover header (no page number)
    hp0 = sec0.header.paragraphs[0]
    hp0.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hr0 = hp0.add_run("第二十届全国大学生软件创新大赛 · 区域赛初赛")
    set_run_font(hr0, size_pt=9, color=RGBColor(0x6B, 0x72, 0x80))
    pb0 = OxmlElement("w:pBdr")
    bot0 = OxmlElement("w:bottom")
    for k, v in {"val": "single", "sz": "4", "color": "777777", "space": "4"}.items():
        bot0.set(qn("w:" + k), v)
    pb0.append(bot0)
    hp0._p.get_or_add_pPr().append(pb0)

    def cover_line(text, size_pt, after_pt=12, bold=False, east_asia="宋体"):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.space_after = Pt(after_pt)
        r = p.add_run(text)
        set_run_font(r, east_asia=east_asia, size_pt=size_pt, bold=bold)
        return p

    cover_line("", 12, 48)
    cover_line("第二十届全国大学生", 26, 6, True, "黑体")
    cover_line("软件创新大赛", 26, 22, True, "黑体")
    cover_line("区域赛初赛", 16, 12, False, "宋体")
    cover_line("项目计划书", 22, 40, True, "黑体")
    cover_line("作品名称：知阅启思——多模态课程文档智能研学平台", 14, 10, True, "宋体")
    cover_line("参赛方向：赛题一：AI 赋能学习生产力", 14, 10, False, "宋体")
    cover_line("评审模式：匿名评审（不含学校与个人身份信息）", 14, 10, False, "宋体")
    cover_line("文档版本：V2.0", 14, 58, False, "宋体")
    cover_line("2026 年 12 月", 14, 0, False, "宋体")

    # Body section with TOC + page numbers starting at 1
    sec1 = doc.add_section(WD_SECTION_START.NEW_PAGE)
    sec1.header.is_linked_to_previous = False
    sec1.footer.is_linked_to_previous = False
    hp1 = sec1.header.paragraphs[0]
    hp1.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    hr1 = hp1.add_run("知阅启思——多模态课程文档智能研学平台  |  第二十届全国大学生软件创新大赛")
    set_run_font(hr1, size_pt=9, color=RGBColor(0x6B, 0x72, 0x80))
    pb1 = OxmlElement("w:pBdr")
    bot1 = OxmlElement("w:bottom")
    for k, v in {"val": "single", "sz": "4", "color": "777777", "space": "4"}.items():
        bot1.set(qn("w:" + k), v)
    pb1.append(bot1)
    hp1._p.get_or_add_pPr().append(pb1)

    fp1 = sec1.footer.paragraphs[0]
    fp1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_page_number_field(fp1)
    pn = OxmlElement("w:pgNumType")
    pn.set(qn("w:start"), "1")
    sec1._sectPr.append(pn)

    # TOC page
    tp = doc.add_paragraph()
    tp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tp.paragraph_format.first_line_indent = Pt(0)
    tp.paragraph_format.space_after = Pt(14)
    tr = tp.add_run("目  录")
    set_run_font(tr, east_asia="黑体", size_pt=22, bold=True)
    toc_p = doc.add_paragraph()
    toc_p.paragraph_format.first_line_indent = Pt(0)
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), 'TOC \\o "1-2" \\h \\z \\u')
    toc_p._p.append(fld)
    doc.add_page_break()

    lines = MD_PATH.read_text(encoding="utf-8").splitlines()
    i = 0
    n = len(lines)
    fig_idx = 0

    while i < n:
        raw = lines[i].rstrip()
        s = raw.strip()
        if not s:
            i += 1
            continue

        if s.startswith("$$") and s.endswith("$$") and len(s) > 4:
            expr = s[2:-2].strip()
            expr = (expr.replace(r"\cos", "cos").replace(r"\phi", "φ").replace(r"\tau", "τ")
                    .replace(r"\ge", "≥").replace(r"\sum_{m=1}^{M}", "Σ_{m=1..M}")
                    .replace(r"\frac{|B_m|}{N}", "(|B_m| / N)").replace(r"\frac{t}{9S}", "t / (9S)")
                    .replace(r"\mathrm{ECE}", "ECE").replace(r"\mathrm{acc}", "acc").replace(r"\mathrm{conf}", "conf")
                    .replace(r"\bigl(", "(").replace(r"\bigr)", ")").replace(r"\bigl|", "|").replace(r"\bigr|", "|")
                    .replace(r"\left(", "(").replace(r"\right)", ")").replace(r"\,", " "))
            ep = doc.add_paragraph()
            ep.alignment = WD_ALIGN_PARAGRAPH.CENTER
            ep.paragraph_format.first_line_indent = Pt(0)
            ep.paragraph_format.space_before = Pt(4)
            ep.paragraph_format.space_after = Pt(4)
            r = ep.add_run(expr)
            set_run_font(r, ascii_font="Times New Roman", size_pt=11.5, bold=False)
            i += 1
            continue

        if s.startswith("# "):
            p = doc.add_heading(level=1)
            add_inline_runs(p, s[2:].strip(), size_pt=16, base_bold=True, east_asia="黑体")
            i += 1
            continue
        if s.startswith("## "):
            p = doc.add_heading(level=2)
            add_inline_runs(p, s[3:].strip(), size_pt=14, base_bold=True, east_asia="宋体")
            i += 1
            continue
        if s.startswith("### "):
            p = doc.add_heading(level=3)
            add_inline_runs(p, s[4:].strip(), size_pt=12, base_bold=True, east_asia="宋体")
            i += 1
            continue

        img_m = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", s)
        if img_m:
            fig_idx += 1
            cap = img_m.group(1).strip()
            img_path = (PRELIM_DIR / img_m.group(2).strip()).resolve()
            ip = doc.add_paragraph()
            ip.alignment = WD_ALIGN_PARAGRAPH.CENTER
            ip.paragraph_format.first_line_indent = Pt(0)
            ip.paragraph_format.keep_with_next = True
            ip.paragraph_format.space_before = Pt(6)
            ip.paragraph_format.space_after = Pt(3)
            ip.add_run().add_picture(str(img_path), width=Cm(15.2))
            cp = doc.add_paragraph()
            cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
            cp.paragraph_format.first_line_indent = Pt(0)
            cp.paragraph_format.space_after = Pt(8)
            cr = cp.add_run(f"图 {fig_idx}  {cap}")
            set_run_font(cr, size_pt=10.5, bold=True)
            i += 1
            continue

        if s.startswith("|") and i + 1 < n and re.match(r"^\|[\s:\-|]+\|$", lines[i + 1].strip()):
            headers = [c.strip() for c in s.strip("|").split("|")]
            i += 2
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                cols = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                while len(cols) < len(headers):
                    cols.append("")
                rows.append(cols[:len(headers)])
                i += 1
            j = i
            while j < n and not lines[j].strip():
                j += 1
            cap_text = None
            if j < n and re.match(r"^表\s*\d+", lines[j].strip()):
                cap_text = lines[j].strip()
                i = j + 1

            if cap_text:
                cp = doc.add_paragraph()
                cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
                cp.paragraph_format.first_line_indent = Pt(0)
                cp.paragraph_format.keep_with_next = True
                cp.paragraph_format.space_before = Pt(6)
                cp.paragraph_format.space_after = Pt(3)
                cr = cp.add_run(cap_text)
                set_run_font(cr, size_pt=10.5, bold=True)

            t = doc.add_table(rows=1, cols=len(headers))
            t.autofit = True
            borders = OxmlElement("w:tblBorders")
            for side, sz in (("top", "8"), ("bottom", "8"), ("left", "4"), ("right", "4"), ("insideH", "4"), ("insideV", "4")):
                el = OxmlElement("w:" + side)
                el.set(qn("w:val"), "single")
                el.set(qn("w:sz"), sz)
                el.set(qn("w:color"), "333333" if sz == "8" else "999999")
                borders.append(el)
            t._tbl.tblPr.append(borders)

            for ci, htxt in enumerate(headers):
                cell = t.rows[0].cells[ci]
                set_cell_margins(cell)
                set_cell_shading(cell, "F3F5F8")
                p = cell.paragraphs[0]
                p.paragraph_format.first_line_indent = Pt(0)
                p.paragraph_format.line_spacing = 1.15
                p.paragraph_format.keep_with_next = True
                add_inline_runs(p, htxt, size_pt=9.5, base_bold=True)
            trPr0 = t.rows[0]._tr.get_or_add_trPr()
            trPr0.append(OxmlElement("w:tblHeader"))
            trPr0.append(OxmlElement("w:cantSplit"))

            for row_data in rows:
                rcells = t.add_row().cells
                trPr = t.rows[-1]._tr.get_or_add_trPr()
                trPr.append(OxmlElement("w:cantSplit"))
                for ci, ctxt in enumerate(row_data):
                    set_cell_margins(rcells[ci])
                    p = rcells[ci].paragraphs[0]
                    p.paragraph_format.first_line_indent = Pt(0)
                    p.paragraph_format.line_spacing = 1.15
                    add_inline_runs(p, ctxt, size_pt=9.5, base_bold=False)
            sp = doc.add_paragraph()
            sp.paragraph_format.space_after = Pt(2)
            continue

        if s.startswith("- "):
            p = doc.add_paragraph()
            p.paragraph_format.first_line_indent = Pt(0)
            p.paragraph_format.left_indent = Pt(20)
            p.paragraph_format.space_after = Pt(3)
            add_inline_runs(p, "• " + s[2:].strip(), size_pt=12)
            i += 1
            continue

        num_m = re.match(r"^(\d+)\.\s+(.*)$", s)
        if num_m:
            p = doc.add_paragraph()
            p.paragraph_format.first_line_indent = Pt(0)
            p.paragraph_format.left_indent = Pt(20)
            p.paragraph_format.space_after = Pt(3)
            add_inline_runs(p, f"{num_m.group(1)}. {num_m.group(2).strip()}", size_pt=12)
            i += 1
            continue

        if re.match(r"^\[\d+\]\s+", s):
            p = doc.add_paragraph()
            p.paragraph_format.first_line_indent = Pt(-18)
            p.paragraph_format.left_indent = Pt(18)
            p.paragraph_format.space_after = Pt(3)
            add_inline_runs(p, s, size_pt=10.5)
            i += 1
            continue

        p = doc.add_paragraph()
        add_inline_runs(p, s, size_pt=12)
        i += 1

    doc.save(str(OUT_DOCX))
    # Refresh Word TOC field silently via PowerShell COM if Word is installed
    ps_script = f"""
$ErrorActionPreference = 'Stop'
$word = $null
try {{
  $word = New-Object -ComObject Word.Application
  $word.Visible = $false
  $word.DisplayAlerts = 0
  $doc = $word.Documents.Open('{str(OUT_DOCX)}')
  $doc.Fields.Update() | Out-Null
  foreach ($toc in $doc.TablesOfContents) {{ $toc.Update() }}
  $doc.Save()
  $doc.Close()
}} finally {{
  if ($word) {{ $word.Quit() }}
}}
"""
    try:
        res = subprocess.run(["powershell", "-NoProfile", "-Command", ps_script], capture_output=True, text=True, timeout=20)
        if res.returncode == 0:
            print("Word TOC refreshed via COM.")
        else:
            print("Word COM TOC refresh skipped/warn:", res.stderr[:200])
    except subprocess.TimeoutExpired:
        print("Word COM TOC refresh timed out after 20s; keeping generated DOCX.")

    shutil.copy2(OUT_DOCX, ROOT_COPY_DOCX)
    print(f"Built DOCX cleanly: {OUT_DOCX} ({OUT_DOCX.stat().st_size} bytes)")
    print(f"Synced root copy:   {ROOT_COPY_DOCX}")


if __name__ == "__main__":
    build_docx()
