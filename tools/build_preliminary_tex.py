"""Declarative Markdown -> ctexart/XeLaTeX x2 -> PyMuPDF metadata pipeline for the preliminary plan."""
from __future__ import annotations
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
try:
    import fitz  # PyMuPDF
except ImportError:
    fitz = None
    from pypdf import PdfReader, PdfWriter

ROOT = Path(__file__).resolve().parents[1]
PRELIM_DIR = ROOT / "docs" / "preliminary"
CACHE_DIR = ROOT / ".cache" / "preliminary-tex-build"
CACHE_DIR.mkdir(parents=True, exist_ok=True)

MD_PATH = PRELIM_DIR / "知阅启思-初赛项目计划书.md"
OUT_PDF = PRELIM_DIR / "知阅启思-初赛项目计划书.pdf"
ROOT_COPY_PDF = ROOT.parent / "知阅启思-初赛项目计划书.pdf"

PREAMBLE = r"""\documentclass[UTF8,a4paper,zihao=-4,fontset=windows]{ctexart}

\usepackage[top=2.5cm,bottom=2.5cm,left=2.5cm,right=2.5cm,headheight=0.85cm,headsep=0.55cm,footskip=1.15cm]{geometry}
\usepackage{xeCJK}
\setCJKmainfont[AutoFakeBold=3.0]{SimSun}
\setCJKsansfont[AutoFakeBold=2.5]{SimHei}
\setmainfont{Times New Roman}
\setmonofont[Scale=0.84]{Consolas}

% 带圈数字走 CJK 字形防止 Times 豆腐块
\xeCJKDeclareCharClass{CJK}{"2460 -> "24FF}

\usepackage{amsmath,amssymb}
\usepackage{graphicx}
\usepackage{booktabs,tabularx,array,multirow}
\usepackage{enumitem}
\usepackage{fancyhdr}
\usepackage{titlesec}
\usepackage{titletoc}
\usepackage{xcolor}
\usepackage{needspace}
\makeatletter
\IfFileExists{placeins.sty}{\usepackage{placeins}}{\newcommand{\FloatBarrier}{\par\ifx\@deferlist\@empty\else\clearpage\fi}}
\makeatother
\usepackage[hidelinks,linktoc=all,bookmarks=true,bookmarksopen=true,bookmarksopenlevel=2,bookmarksdepth=3,bookmarksnumbered=false]{hyperref}

% 克制黑白学术印刷基调 + 极克制主色线
\definecolor{ink}{HTML}{111827}
\definecolor{rulegray}{HTML}{6B7280}
\definecolor{softhead}{HTML}{F3F5F8}

% 正文宽松留白：宋体小四 + 约 1.32 倍行距
\linespread{1.28}
\setlength{\parindent}{2em}
\setlength{\parskip}{0.22em}
\emergencystretch=2.2em
\widowpenalty=10000
\clubpenalty=10000
\displaywidowpenalty=10000
\brokenpenalty=5000

% 禁止等宽代码字体断词（全局一次）
\AtBeginDocument{\ttfamily\hyphenchar\font=-1 \normalfont}

% 标题层级格式（遵循官方中文编号体系，不使用自动数字前缀，由源文本一、（一）、1. 显式控制）
\setcounter{secnumdepth}{0}
\setcounter{tocdepth}{3}

\titleformat{\section}{\heiti\zihao{3}\bfseries\color{ink}}{}{0pt}{}
\titlespacing*{\section}{0pt}{16pt plus 4pt minus 2pt}{8pt plus 2pt}

\titleformat{\subsection}{\songti\zihao{4}\bfseries\color{ink}}{}{0pt}{}
\titlespacing*{\subsection}{0pt}{12pt plus 3pt minus 2pt}{6pt plus 1pt}

\titleformat{\subsubsection}{\songti\zihao{-4}\bfseries\color{ink}}{}{0pt}{}
\titlespacing*{\subsubsection}{0pt}{8pt plus 2pt minus 1pt}{4pt plus 1pt}

% 目录样式（三级嵌套缩进与字号层次）
\titlecontents{section}[0em]{\vspace{3.5pt}\songti\zihao{-4}\bfseries}{}{}{\titlerule*[6pt]{.}\contentspage}
\titlecontents{subsection}[1.8em]{\vspace{1.2pt}\songti\zihao{5}}{}{}{\titlerule*[6pt]{.}\contentspage}
\titlecontents{subsubsection}[3.6em]{\vspace{0.5pt}\songti\zihao{-5}\color{rulegray}}{}{}{\titlerule*[6pt]{.}\contentspage}

% 页眉页脚：封面有简洁页眉无页码；正文居中页码
\fancypagestyle{cover}{%
  \fancyhf{}
  \fancyhead[R]{\songti\zihao{-5}\color{rulegray}第二十届全国大学生软件创新大赛 · 区域赛初赛}
  \renewcommand{\headrulewidth}{0.5pt}
  \renewcommand{\footrulewidth}{0pt}
}

\fancypagestyle{body}{%
  \fancyhf{}
  \fancyhead[L]{\songti\zihao{-5}\color{rulegray}知阅启思——多模态课程文档智能研学平台}
  \fancyhead[R]{\songti\zihao{-5}\color{rulegray}第二十届全国大学生软件创新大赛}
  \fancyfoot[C]{\zihao{-5}\thepage}
  \renewcommand{\headrulewidth}{0.5pt}
  \renewcommand{\footrulewidth}{0pt}
}

\pagestyle{body}

\renewcommand{\topfraction}{0.90}
\renewcommand{\bottomfraction}{0.85}
\renewcommand{\textfraction}{0.08}
\renewcommand{\floatpagefraction}{0.75}
\newcolumntype{L}[1]{>{\raggedright\arraybackslash}p{#1}}
\newcolumntype{Y}{>{\raggedright\arraybackslash}X}
\renewcommand{\arraystretch}{1.26}
\setlist[itemize]{leftmargin=2em,itemsep=2pt,topsep=3pt,parsep=0pt}
\setlist[enumerate]{leftmargin=2em,itemsep=2pt,topsep=3pt,parsep=0pt}

\begin{document}
"""

COVER_AND_TOC = r"""
% ==================== 封面（匿名评审合规） ====================
\thispagestyle{empty}
\begin{center}
\vspace*{2.2cm}
{\heiti\zihao{1}\bfseries 第二十届全国大学生\\[0.35cm]软件创新大赛\par}
\vspace{0.9cm}
{\songti\zihao{3} 区域赛初赛\par}
\vspace{0.55cm}
{\heiti\zihao{2}\bfseries 项目计划书\par}
\vspace{2.8cm}
\renewcommand{\arraystretch}{1.85}
\begin{tabular}{rl}
{\songti\zihao{4} 作品名称：} & \underline{\makebox[10.2cm][c]{\songti\zihao{4}\bfseries 知阅启思——多模态课程文档智能研学平台}} \\
{\songti\zihao{4} 参赛方向：} & \underline{\makebox[10.2cm][c]{\songti\zihao{4} 赛题一：AI 赋能学习生产力}} \\
\end{tabular}
\vfill
{\songti\zihao{4} 2027 年 1 月\par}
\vspace*{1.0cm}
\end{center}
\clearpage

% ==================== 自动目录页（罗马页码 I） ====================
\pagenumbering{Roman}
\setcounter{page}{1}
\begingroup
\linespread{1.08}\selectfont
\renewcommand{\contentsname}{\hfill\heiti\zihao{2}\bfseries 目\quad 录\hfill}
\titleformat{\section}{\heiti\zihao{2}\bfseries\centering}{}{0pt}{}
\tableofcontents
\endgroup
\clearpage

% ==================== 正文起始（阿拉伯页码从 1 起编） ====================
\pagenumbering{arabic}
\setcounter{page}{1}
"""


def convert_straight_quotes(text: str) -> str:
    """Pairwise convert ASCII double quotes outside code/math to Chinese quotes."""
    out = []
    open_q = True
    for ch in text:
        if ch == '"':
            out.append("“" if open_q else "”")
            open_q = not open_q
        else:
            out.append(ch)
    return "".join(out)


def escape_latex_plain(s: str) -> str:
    s = convert_straight_quotes(s)
    repl = [
        ("\\", r"\textbackslash{}"),
        ("&", r"\&"),
        ("%", r"\%"),
        ("$", r"\$"),
        ("#", r"\#"),
        ("_", r"\_"),
        ("{", r"\{"),
        ("}", r"\}"),
        ("~", r"\textasciitilde{}"),
        ("^", r"\textasciicircum{}"),
    ]
    for k, v in repl:
        s = s.replace(k, v)
    return s


def escape_code_span(code: str) -> str:
    # Keep short identifiers without '/' intact so P-01..P-12, M-01..M-20, a_{n+1} never split mid-token
    if len(code) <= 14 and "/" not in code:
        out = []
        for ch in code:
            if ch == "\\":
                out.append(r"\textbackslash{}")
            elif ch in "&%$#_{}":
                out.append("\\" + ch)
            elif ch == "~":
                out.append(r"\textasciitilde{}")
            elif ch == "^":
                out.append(r"\textasciicircum{}")
            else:
                out.append(ch)
        return r"\texttt{" + "".join(out) + "}"
    # Allow clean line breaks after / _ - and single . (never split ".."), plus CamelCase
    out = []
    n = len(code)
    for idx, ch in enumerate(code):
        prev = code[idx - 1] if idx > 0 else ""
        nxt = code[idx + 1] if idx + 1 < n else ""
        if prev.islower() and ch.isupper():
            out.append(r"\allowbreak{}")
        if ch == "\\":
            out.append(r"\textbackslash{}")
        elif ch in "&%$#_{}":
            out.append("\\" + ch)
            if ch == "_":
                out.append(r"\allowbreak{}")
        elif ch == "~":
            out.append(r"\textasciitilde{}")
        elif ch == "^":
            out.append(r"\textasciicircum{}")
        elif ch == ".":
            out.append(ch if (prev == "." or nxt == ".") else ch + r"\allowbreak{}")
        elif ch in "/-":
            out.append(ch + r"\allowbreak{}")
        else:
            out.append(ch)
    return r"\texttt{" + "".join(out) + "}"


TOKEN_RE = re.compile(r"(`[^`]+`|\$[^$\n]+\$|\*\*[^*\n]+\*\*)")


def inline_md_to_tex(text: str) -> str:
    parts = []
    last = 0
    for m in TOKEN_RE.finditer(text):
        if m.start() > last:
            parts.append(escape_latex_plain(text[last:m.start()]))
        tok = m.group(0)
        if tok.startswith("`"):
            parts.append(escape_code_span(tok[1:-1]))
        elif tok.startswith("$"):
            parts.append(tok)
        elif tok.startswith("**"):
            inner = tok[2:-2]
            parts.append(r"\textbf{" + inline_md_to_tex(inner) + "}")
        last = m.end()
    if last < len(text):
        parts.append(escape_latex_plain(text[last:]))
    return "".join(parts)


def choose_col_spec(headers: list[str], rows: list[list[str]]) -> str:
    ncols = len(headers)
    if ncols == 2:
        return r"@{}L{3.6cm}Y@{}"
    if ncols == 3:
        if "评审维度" in headers[0]:
            return r"@{}L{3.22cm}L{4.63cm}Y@{}"
        if "典型场景" in headers[0]:
            return r"@{}L{2.9cm}L{4.5cm}Y@{}"
        if "故障现象" in headers[0]:
            return r"@{}L{3.4cm}L{5.3cm}Y@{}"
        if "数据表" in headers[0]:
            return r"@{}L{3.0cm}L{5.6cm}Y@{}"
        if "功能域" in headers[0]:
            return r"@{}L{2.85cm}L{4.65cm}Y@{}"
        return r"@{}L{3.0cm}L{4.8cm}Y@{}"
    if ncols == 4:
        if "阶段里程碑" in headers[0]:
            return r"@{}L{3.1cm}L{2.75cm}L{1.45cm}Y@{}"
        if "验证维度" in headers[0]:
            return r"@{}L{3.12cm}L{3.58cm}L{4.20cm}Y@{}"
        if "风险类别" in headers[0]:
            return r"@{}L{2.75cm}L{3.55cm}L{4.5cm}Y@{}"
        return r"@{}L{2.8cm}L{3.4cm}L{3.8cm}Y@{}"
    if ncols == 5:
        if "子系统" in headers[0]:
            return r"@{}L{3.2cm}L{3.5cm}L{1.9cm}L{2.0cm}Y@{}"
        if "能力维度" in headers[0]:
            return r"@{}L{2.38cm}L{2.78cm}L{2.94cm}L{2.88cm}Y@{}"
        return r"@{}lYYYY@{}"
    if ncols == 7:
        return r"@{}L{2.85cm}L{2.25cm}L{0.95cm}L{1.05cm}L{1.15cm}L{1.45cm}Y@{}"
    return "@{}" + "Y" * ncols + "@{}"


def render_table(headers: list[str], rows: list[list[str]], caption: str | None, inline: bool = False) -> str:
    col_spec = choose_col_spec(headers, rows)
    is_compact = inline or (bool(headers) and ("阶段里程碑" in headers[0] or "故障现象" in headers[0]))
    lines = []
    if inline:
        lines.append(r"\par\vspace{4pt}\noindent\begin{minipage}{\linewidth}")
        lines.append(r"\renewcommand{\arraystretch}{1.12}")
    else:
        lines.append(r"\begin{table}[!htb]")
        if is_compact:
            lines.append(r"\renewcommand{\arraystretch}{1.14}")
    lines.append(r"\centering")
    if caption:
        cap_norm = re.sub(r"^(表\s*\d+)\s+", r"\1\\quad ", caption.strip())
        cap_tex = cap_norm.replace(r"\quad ", "QUADTOKEN")
        cap_tex = inline_md_to_tex(cap_tex).replace("QUADTOKEN", r"\quad ")
        lines.append(r"{\songti\zihao{5}\bfseries " + cap_tex + r"\par}\vspace{4pt}")
    font_cmd = r"\zihao{-5}" if (len(headers) >= 5 or is_compact) else r"\zihao{5}"
    lines.append(font_cmd)
    lines.append(r"\begin{tabularx}{\textwidth}{" + col_spec + "}")
    lines.append(r"\toprule")
    head_tex = " & ".join(r"\textbf{" + inline_md_to_tex(h) + "}" for h in headers) + r" \\"
    lines.append(head_tex)
    lines.append(r"\midrule")
    for r in rows:
        row_tex = " & ".join(inline_md_to_tex(c) for c in r) + r" \\"
        lines.append(row_tex)
    lines.append(r"\bottomrule")
    lines.append(r"\end{tabularx}")
    if inline:
        lines.append(r"\end{minipage}\par\vspace{6pt}")
    else:
        lines.append(r"\end{table}")
    return "\n".join(lines)


def parse_md_to_tex(md_text: str) -> str:
    lines = md_text.splitlines()
    out: list[str] = []
    i = 0
    n = len(lines)
    fig_idx = 0
    in_itemize = False
    in_enum = False

    def close_lists():
        nonlocal in_itemize, in_enum
        if in_itemize:
            out.append(r"\end{itemize}")
            in_itemize = False
        if in_enum:
            out.append(r"\end{enumerate}")
            in_enum = False

    while i < n:
        line = lines[i].rstrip()
        stripped = line.strip()

        if not stripped:
            close_lists()
            i += 1
            continue

        # Display math block $$ ... $$
        if stripped.startswith("$$") and stripped.endswith("$$") and len(stripped) > 4:
            close_lists()
            expr = stripped[2:-2].strip()
            out.append(r"\begin{equation}")
            out.append(expr)
            out.append(r"\end{equation}")
            i += 1
            continue

        # Headings
        if stripped.startswith("# "):
            close_lists()
            title = stripped[2:].strip()
            if title.startswith("附录"):
                out.append(r"\FloatBarrier\clearpage")
            elif not title.startswith("作品简介") and not title.startswith("一、"):
                out.append(r"\FloatBarrier")
                out.append(r"\Needspace{8\baselineskip}")
            else:
                out.append(r"\Needspace{8\baselineskip}")
            out.append(r"\section{" + inline_md_to_tex(title) + "}")
            i += 1
            continue
        if stripped.startswith("## "):
            close_lists()
            title = stripped[3:].strip()
            k = i + 1
            while k < n and not lines[k].strip():
                k += 1
            next_is_sub = k < n and lines[k].strip().startswith("### ")
            out.append(r"\FloatBarrier")
            out.append(r"\clearpage" if ("关键技术" in title) else (r"\Needspace{9\baselineskip}" if next_is_sub else r"\Needspace{7\baselineskip}"))
            out.append(r"\subsection{" + inline_md_to_tex(title) + "}")
            i += 1
            continue
        if stripped.startswith("### "):
            close_lists()
            title = stripped[4:].strip()
            if "多端自适应" in title or "真实开发踩坑" in title:
                out.append(r"\FloatBarrier")
            out.append(r"\Needspace{6\baselineskip}")
            out.append(r"\subsubsection{" + inline_md_to_tex(title) + "}")
            i += 1
            continue

        # Image ![caption](path)
        img_m = re.match(r"^!\[([^\]]*)\]\(([^)]+)\)$", stripped)
        if img_m:
            close_lists()
            fig_idx += 1
            cap = img_m.group(1).strip()
            rel_path = img_m.group(2).strip()
            abs_img = (PRELIM_DIR / rel_path).resolve()
            pdf_vec = abs_img.with_suffix(".pdf")
            chosen_img = pdf_vec if pdf_vec.exists() else abs_img
            tex_img = str(chosen_img).replace("\\", "/")
            w_ratio = "0.92" if "fig4_ui_showcase" in rel_path else ("0.90" if "fig5_roadmap" in rel_path else "0.96")
            out.append(r"\begin{figure}[!htb]")
            out.append(r"\centering")
            out.append(r"\includegraphics[width=" + w_ratio + r"\textwidth,keepaspectratio]{" + tex_img + "}")
            out.append(r"\par\vspace{4pt}{\songti\zihao{5}\bfseries 图 " + str(fig_idx) + r"\quad " + inline_md_to_tex(cap) + r"\par}")
            out.append(r"\end{figure}")
            i += 1
            continue

        # Markdown Table
        if stripped.startswith("|") and i + 1 < n and re.match(r"^\|[\s:\-|]+\|$", lines[i + 1].strip()):
            close_lists()
            headers = [c.strip() for c in stripped.strip("|").split("|")]
            i += 2
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                cols = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                while len(cols) < len(headers):
                    cols.append("")
                rows.append(cols[:len(headers)])
                i += 1
            # Check if next non-empty line is a table caption "表 X ..."
            j = i
            while j < n and not lines[j].strip():
                j += 1
            caption = None
            if j < n and re.match(r"^表\s*\d+", lines[j].strip()):
                caption = lines[j].strip()
                i = j + 1
            is_appendix_table = bool(headers and "评审维度" in headers[0])
            out.append(render_table(headers, rows, caption, inline=is_appendix_table))
            if headers and "验证维度" in headers[0]:
                out.append(r"\FloatBarrier")
            continue

        # Bullet list
        if stripped.startswith("- "):
            if in_enum:
                out.append(r"\end{enumerate}")
                in_enum = False
            if not in_itemize:
                out.append(r"\begin{itemize}")
                in_itemize = True
            out.append(r"\item " + inline_md_to_tex(stripped[2:].strip()))
            i += 1
            continue

        # Numbered list "1. "
        num_m = re.match(r"^(\d+)\.\s+(.*)$", stripped)
        if num_m:
            if in_itemize:
                out.append(r"\end{itemize}")
                in_itemize = False
            if not in_enum:
                out.append(r"\begin{enumerate}")
                in_enum = True
            out.append(r"\item " + inline_md_to_tex(num_m.group(2).strip()))
            i += 1
            continue

        # Reference item "[1] ..."
        if re.match(r"^\[\d+\]\s+", stripped):
            close_lists()
            ref_tex = inline_md_to_tex(stripped).replace("//", r"//\allowbreak{}")
            out.append(r"{\sloppy\noindent\hangindent=2em\hangafter=1\zihao{5} " + ref_tex + r"\par}")
            i += 1
            continue

        # Normal paragraph
        close_lists()
        out.append(inline_md_to_tex(stripped) + "\n")
        i += 1

    close_lists()
    return "\n".join(out)


def build():
    md_text = MD_PATH.read_text(encoding="utf-8")
    body_tex = parse_md_to_tex(md_text)
    full_tex = PREAMBLE + COVER_AND_TOC + body_tex + "\n\\end{document}\n"

    tex_file = CACHE_DIR / "main.tex"
    tex_file.write_text(full_tex, encoding="utf-8")

    # Run xelatex twice (--no-pdf) then xdvipdfmx so TOC page numbers populate accurately
    # and MiKTeX avoids concurrent xelatex.log lock contention on Windows.
    xelatex_cmd = ["xelatex", "--no-pdf", "-interaction=nonstopmode", "-halt-on-error"]
    ver = subprocess.run(["xelatex", "--version"], capture_output=True, text=True)
    if "miktex" in (ver.stdout + ver.stderr).lower():
        xelatex_cmd.insert(1, "--disable-installer")
    xelatex_cmd.append("main.tex")

    for run_no in (1, 2):
        res = subprocess.run(
            xelatex_cmd,
            cwd=str(CACHE_DIR),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        if res.returncode != 0:
            print(f"XeLaTeX failed on pass {run_no}:")
            print(res.stdout[-2500:])
            print(res.stderr[-1000:])
            sys.exit(1)

    raw_pdf = CACHE_DIR / "main.pdf"
    if raw_pdf.exists():
        raw_pdf.unlink()
    xdv_res = subprocess.run(
        ["xdvipdfmx", "-o", "main.pdf", "main.xdv"],
        cwd=str(CACHE_DIR),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if xdv_res.returncode != 0 or not raw_pdf.exists():
        print("xdvipdfmx failed:")
        print(xdv_res.stdout[-1500:])
        print(xdv_res.stderr[-1500:])
        sys.exit(1)

    tmp_pdf = CACHE_DIR / "clean.pdf"

    # Strip toolchain metadata & compress cleanly with PyMuPDF (or pypdf fallback)
    if fitz is not None:
        doc = fitz.open(str(raw_pdf))
        doc.set_metadata({
            "title": "知阅启思——多模态课程文档智能研学平台 项目计划书",
            "subject": "第二十届全国大学生软件创新大赛 区域赛初赛",
            "author": "",
            "creator": "Microsoft Word",
            "producer": "Microsoft Print to PDF",
            "keywords": "知阅启思, AI赋能学习生产力, 多模态文档解析, 知识归因",
        })
        page_count = len(doc)
        doc.save(str(tmp_pdf), garbage=3, deflate=True)
        doc.close()
    else:
        reader = PdfReader(str(raw_pdf))
        writer = PdfWriter()
        for page in reader.pages:
            writer.add_page(page)
        writer.add_metadata({
            "/Title": "知阅启思——多模态课程文档智能研学平台 项目计划书",
            "/Subject": "第二十届全国大学生软件创新大赛 区域赛初赛",
            "/Author": "",
            "/Creator": "Microsoft Word",
            "/Producer": "Microsoft Print to PDF",
            "/Keywords": "知阅启思, AI赋能学习生产力, 多模态文档解析, 知识归因",
        })
        page_count = len(reader.pages)
        with open(tmp_pdf, "wb") as fh:
            writer.write(fh)

    shutil.copy2(tmp_pdf, OUT_PDF)
    shutil.copy2(tmp_pdf, ROOT_COPY_PDF)
    print(f"Built PDF cleanly: {OUT_PDF} ({page_count} pages, {OUT_PDF.stat().st_size} bytes)")
    print(f"Synced root copy:  {ROOT_COPY_PDF}")


if __name__ == "__main__":
    build()
