"""Generate Word companions from the authoritative submission text; no PPT editing."""
from pathlib import Path
import os, re, shutil, subprocess

ROOT = Path(__file__).resolve().parents[1]
PLANNING = ROOT / 'docs/planning'


def find_pandoc() -> str:
    local = ROOT / '.cache/office-tools/pypandoc/files/pandoc.exe'
    if local.exists():
        return str(local)
    system = shutil.which('pandoc')
    if system:
        return system
    raise FileNotFoundError('pandoc executable not found in .cache or PATH')


def render_pdf_page_to_png(pdf_path: Path, png_path: Path, scale: float = 2.0) -> None:
    try:
        import fitz  # type: ignore

        doc = fitz.open(pdf_path)
        doc[0].get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False).save(png_path)
        return
    except ImportError:
        pass
    import pypdfium2 as pdfium  # type: ignore

    doc = pdfium.PdfDocument(str(pdf_path))
    doc[0].render(scale=scale).to_pil().save(png_path)


def build_reference_doc(sub: Path) -> Path:
    out = ROOT / '.cache/office-reference.docx'
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        from docx import Document  # type: ignore
        from docx.shared import Cm, Pt, RGBColor  # type: ignore
        from docx.oxml import OxmlElement  # type: ignore
        from docx.oxml.ns import qn  # type: ignore

        doc = Document()
        sec = doc.sections[0]
        sec.page_width = Cm(21)
        sec.page_height = Cm(29.7)
        sec.left_margin = sec.right_margin = Cm(2.3)
        sec.top_margin = sec.bottom_margin = Cm(2.2)
        for name in ['Normal', 'Title', 'Heading 1', 'Heading 2', 'Heading 3', 'Caption']:
            style = doc.styles[name]
            style.font.name = '宋体'
            style.font.color.rgb = RGBColor(0x1A, 0x20, 0x2C)
            style.element.get_or_add_rPr().rFonts.set(qn('w:eastAsia'), '宋体')
            style.font.size = Pt(11 if name == 'Normal' else 15 if name == 'Title' else 12)
            style.paragraph_format.space_after = Pt(7)
            style.paragraph_format.line_spacing = 1.15
        p = sec.footer.paragraphs[0]
        p.alignment = 2
        fld = OxmlElement('w:fldSimple')
        fld.set(qn('w:instr'), 'PAGE')
        p._p.append(fld)
        doc.save(out)
        return out
    except ImportError:
        existing = sub / '01-project-plan.docx'
        if existing.exists() and not out.exists():
            shutil.copy2(existing, out)
        return out


def set_row_no_split(row, OxmlElement, qn):
    trpr = row._tr.get_or_add_trPr()
    if trpr.find(qn('w:cantSplit')) is not None:
        return
    cant = OxmlElement('w:cantSplit')
    later = {
        qn('w:trHeight'),
        qn('w:tblHeader'),
        qn('w:tblCellSpacing'),
        qn('w:jc'),
        qn('w:hidden'),
        qn('w:ins'),
        qn('w:del'),
        qn('w:trPrChange'),
    }
    for idx, child in enumerate(list(trpr)):
        if child.tag in later:
            trpr.insert(idx, cant)
            return
    trpr.append(cant)


def postprocess_docx(docx_path: Path) -> None:
    try:
        from docx import Document  # type: ignore
        from docx.shared import Cm, Pt  # type: ignore
        from docx.oxml import OxmlElement  # type: ignore
        from docx.oxml.ns import qn  # type: ignore
    except ImportError:
        return

    doc = Document(docx_path)
    for table in doc.tables:
        table.autofit = True
        if not len(table.columns):
            n = max((len(r._tr.tc_lst) for r in table.rows), default=1)
            for _ in range(n):
                col = OxmlElement('w:gridCol')
                col.set(qn('w:w'), str(int(9300 / n)))
                table._tbl.tblGrid.append(col)
        for col in table.columns:
            col.width = Cm(16.4 / len(table.columns))
        for row in table.rows:
            for cell in row.cells:
                cell.width = Cm(16.4 / len(table.columns))
                for para in cell.paragraphs:
                    for run in para.runs:
                        run.font.size = Pt(9)
    for p in doc.paragraphs:
        if p.style is not None and p.style.name.startswith('Heading'):
            p.paragraph_format.keep_with_next = True
        nxt = p._p.getnext()
        if nxt is not None and nxt.tag == qn('w:tbl'):
            p.paragraph_format.keep_with_next = True
        if p._p.findall('.//' + qn('w:drawing')):
            p.paragraph_format.keep_with_next = True
    for table in doc.tables:
        header = table.rows[0]._tr
        trpr = header.get_or_add_trPr()
        if trpr.find(qn('w:tblHeader')) is None:
            trpr.append(OxmlElement('w:tblHeader'))
        for cell in table.rows[0].cells:
            for para in cell.paragraphs:
                para.paragraph_format.keep_with_next = True
        for row in table.rows:
            set_row_no_split(row, OxmlElement, qn)
    doc.save(docx_path)


def convert_words() -> None:
    pandoc = find_pandoc()
    sub = ROOT / 'docs/submission'
    ref = build_reference_doc(sub)
    env = os.environ.copy()
    env.setdefault('MIKTEX_AUTOINSTALL', 'no')

    for f in sorted(sub.glob('0*.tex')):
        source = f.read_text(encoding='utf-8')
        while r'\begin{tabularx}' in source:
            start = source.index(r'\begin{tabularx}')
            pos = start + len(r'\begin{tabularx}')

            def group(idx: int):
                while source[idx].isspace():
                    idx += 1
                begin = idx
                depth = 1
                idx += 1
                while depth:
                    if source[idx] == '{':
                        depth += 1
                    elif source[idx] == '}':
                        depth -= 1
                    idx += 1
                return source[begin + 1 : idx - 1], idx

            _, pos = group(pos)
            spec, pos = group(pos)
            spec = re.sub(r'[@><!]\{[^{}]*\}', '', spec)
            spec = re.sub(r'[pmb]\{[^{}]*\}', 'l', spec)
            count = len(re.findall(r'[lcrXY]', spec))
            if not count:
                raise ValueError('Cannot parse table columns: ' + spec)
            source = source[:start] + r'\begin{longtable}{' + 'l' * count + '}' + source[pos:]
        source = source.replace(r'\end{tabularx}', r'\end{longtable}')

        def diagram(match):
            folder = ROOT / '.cache/word-diagrams' / f.stem
            folder.mkdir(parents=True, exist_ok=True)
            preamble = r'''\documentclass[UTF8,a4paper,11pt]{ctexart}
\usepackage{geometry}
\geometry{left=1cm,right=1cm,top=1cm,bottom=1cm}
\usepackage{amsmath,graphicx,xcolor,tikz}
\pagestyle{empty}
\usetikzlibrary{arrows.meta,positioning,shapes.geometric,calc}
\definecolor{ink}{HTML}{1A202C}
\definecolor{accent}{HTML}{1B3A5C}
\definecolor{muted}{HTML}{5A6577}
\definecolor{line}{HTML}{CBD5E1}
\definecolor{soft}{HTML}{F4F7FA}
\begin{document}
\begin{center}
'''
            full_tex = preamble + match.group() + r'\end{center}\end{document}'
            for existing_tex in sorted(folder.glob('diagram-*.tex')):
                existing_png = existing_tex.with_suffix('.png')
                if existing_png.exists() and existing_png.stat().st_size > 1000:
                    try:
                        if existing_tex.read_text(encoding='utf-8') == full_tex:
                            return r'\includegraphics[width=\textwidth]{' + existing_png.as_posix() + '}'
                    except Exception:
                        pass
            index = len(list(folder.glob('diagram-*.tex'))) + 1
            tex = folder / f'diagram-{index}.tex'
            tex.write_text(full_tex, encoding='utf-8')
            ps_cmd = (
                f"xelatex --disable-installer --no-pdf -halt-on-error -interaction=nonstopmode '{tex.name}'; "
                f"if ($LASTEXITCODE -ne 0) {{ exit $LASTEXITCODE }}; "
                f"xdvipdfmx -o '{tex.with_suffix('.pdf').name}' '{tex.with_suffix('.xdv').name}'"
            )
            result = subprocess.run(
                ['powershell', '-NoProfile', '-Command', ps_cmd],
                cwd=folder,
                env=env,
                timeout=60,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
            if not tex.with_suffix('.pdf').exists():
                raise RuntimeError(result.stdout.decode('utf-8', errors='replace')[-2500:])
            png = tex.with_suffix('.png')
            render_pdf_page_to_png(tex.with_suffix('.pdf'), png, scale=2.2)
            # Crop surrounding white margin so Word embeds a tight diagram.
            from PIL import Image, ImageChops  # type: ignore

            img = Image.open(png).convert('RGB')
            bg = Image.new('RGB', img.size, (255, 255, 255))
            bbox = ImageChops.difference(img, bg).getbbox()
            if bbox:
                pad = 16
                x0 = max(0, bbox[0] - pad)
                y0 = max(0, bbox[1] - pad)
                x1 = min(img.width, bbox[2] + pad)
                y1 = min(img.height, bbox[3] + pad)
                img.crop((x0, y0, x1, y1)).save(png)
            return r'\includegraphics[width=\textwidth]{' + png.as_posix() + '}'

        source = re.sub(r'\\begin\{tikzpicture\}.*?\\end\{tikzpicture\}', diagram, source, flags=re.S)
        revision = (
            '\\section*{文档修订历史}\n'
            '版本 V1.0（2026-12-23）：建立正式提交稿，统一 34 学科统计口径、匿名规范与六份材料结构。\n\n'
            '版本 V1.1（2026-12-27）：同步 2026-12-27 全栈复测数据（前端 71、后端 172/173、AI 281、覆盖率 86.15%）；'
            '修正 TTL 清理、Docker Compose 服务范围等事实表述；按官方模板补齐修订历史与章节名称。\n\n'
            '版本 V1.2（2026-12-30）：同步全栈复测基线（后端 173/174、全栈 525 项通过）、'
            'Nginx 155 s 超时对齐、408 同义词典落地进度及资源用量估算小节命名。\n\n'
        )
        source = source.replace('\\revisionhistory', revision)
        source = re.sub(r'\\input\{style.tex\}|\\tocpage|\\Needspace\{[^{}]*\}', '', source)
        source = re.sub(
            r'\\submissioncover\{([^}]+)\}\{([^}]+)\}\{([^}]+)\}',
            r'\\section*{知阅启思 · \1}\n\2\n',
            source,
        )
        data = sub / 'verification-data.tex'
        if data.exists():
            macros = {}
            raw = data.read_text(encoding='utf-8')
            for match in re.finditer(r'\\newcommand\{\\(\w+)\}\{', raw):
                depth = 1
                end = match.end()
                while depth and end < len(raw):
                    if raw[end] == '{':
                        depth += 1
                    elif raw[end] == '}':
                        depth -= 1
                    end += 1
                macros[match.group(1)] = raw[match.end() : end - 1]
            for key in sorted(macros, key=len, reverse=True):
                source = re.sub(r'\\' + key + r'(?:\{\})?(?![A-Za-z])', lambda _, v=macros[key]: v, source)

        def path_text(match):
            value = match.group(1)
            for a, b in (
                ('&', r'\&'),
                ('%', r'\%'),
                ('$', r'\$'),
                ('#', r'\#'),
                ('_', r'\_'),
                ('{', r'\{'),
                ('}', r'\}'),
                ('~', r'\textasciitilde{}'),
                ('^', r'\textasciicircum{}'),
            ):
                value = value.replace(a, b)
            return r'\texttt{' + value + '}'

        source = re.sub(r'\\path\{([^{}]*)\}', path_text, source)
        temp = ROOT / '.cache' / ('office-' + f.name)
        temp.parent.mkdir(parents=True, exist_ok=True)
        temp.write_text(source, encoding='utf-8')

        cmd = [pandoc, '-f', 'latex', str(temp), '-t', 'docx', '-o', str(f.with_suffix('.docx'))]
        if ref.exists():
            cmd.insert(-2, '--reference-doc=' + str(ref))
        subprocess.run(cmd, check=True, cwd=sub)
        postprocess_docx(f.with_suffix('.docx'))

        if f.name.startswith('01-'):
            md = PLANNING / '知阅启思-项目制作计划书.md'
            subprocess.run([pandoc, '-f', 'latex', str(temp), '-t', 'gfm', '--wrap=none', '-o', str(md)], check=True, cwd=sub)
            shutil.copy2(f.with_suffix('.docx'), PLANNING / '知阅启思-项目制作计划书.docx')

    for name in ['知阅启思-项目制作计划书.md', '知阅启思-项目制作计划书.docx']:
        outer = ROOT.parent / name
        if outer.exists():
            shutil.copy2(PLANNING / name, outer)


if __name__ == '__main__':
    import sys

    if '--words' in sys.argv:
        convert_words()
