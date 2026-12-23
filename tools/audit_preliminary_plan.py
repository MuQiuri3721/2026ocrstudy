"""Five-Gate Automated Audit (Facts, De-AI, Layout/PyMuPDF, Page Render for Visual Judge, Rubric & Anonymity)."""
from __future__ import annotations
import hashlib
import json
import re
import statistics
import sys
from pathlib import Path
try:
    import fitz
except ImportError:
    fitz = None
    from pypdf import PdfReader
    import pypdfium2 as pdfium

ROOT = Path(__file__).resolve().parents[1]
PRELIM_DIR = ROOT / "docs" / "preliminary"
MD_PATH = PRELIM_DIR / "知阅启思-初赛项目计划书.md"
PDF_PATH = PRELIM_DIR / "知阅启思-初赛项目计划书.pdf"
DOCX_PATH = PRELIM_DIR / "知阅启思-初赛项目计划书.docx"
ROOT_PDF = ROOT.parent / "知阅启思-初赛项目计划书.pdf"
ROOT_DOCX = ROOT.parent / "知阅启思-初赛项目计划书.docx"
RENDER_DIR = ROOT / ".cache" / "preliminary-review-pages"
RENDER_DIR.mkdir(parents=True, exist_ok=True)


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def run_audit():
    md = MD_PATH.read_text(encoding="utf-8")
    if fitz is not None:
        doc = fitz.open(str(PDF_PATH))
        page_texts = [page.get_text("text") for page in doc]
        page_count = len(doc)
    else:
        reader = PdfReader(str(PDF_PATH))
        page_texts = [(page.extract_text() or "") for page in reader.pages]
        page_count = len(reader.pages)
        doc = None
    full_pdf_text = "\n".join(page_texts)

    report = {
        "pages": page_count,
        "pdf_bytes": PDF_PATH.stat().st_size,
        "docx_bytes": DOCX_PATH.stat().st_size,
        "gate1_facts": {},
        "gate2_deai": {},
        "gate3_layout": {},
        "gate5_rubric_anonymity": {},
        "rendered_pages": [],
        "blocking_issues": [],
    }

    # ==================== GATE 1: FACTS ====================
    required_facts = [
        "34 个学科", "4,649", "41,048", "6,634",
        "61/61", "161/162", "259/259", "86.97%",
        "3.81", "6.13", "1.000", "4.55%", "0.00%", "9.09%",
        "78.89%", "97.73%", "195.33", "53,764", "11,927", "7,445",
        "2027 年 1 月 15 日", "2 核 4 GB",
    ]
    missing_facts = [f for f in required_facts if f not in md]
    tables_found = [int(x) for x in re.findall(r"^表\s*(\d+)", md, re.M)]
    tables_seq_ok = tables_found == list(range(1, len(tables_found) + 1)) and len(tables_found) == 11
    figs_found = len(re.findall(r"^!\[[^\]]+\]\([^)]+\)$", md, re.M))
    refs_found = [int(x) for x in re.findall(r"^\[(\d+)\]\s+", md, re.M)]
    refs_seq_ok = refs_found == list(range(1, len(refs_found) + 1)) and len(refs_found) >= 7
    hash_pdf_sync = sha256(PDF_PATH) == sha256(ROOT_PDF)
    hash_docx_sync = sha256(DOCX_PATH) == sha256(ROOT_DOCX)

    report["gate1_facts"] = {
        "missing_facts": missing_facts,
        "tables_found": tables_found,
        "tables_seq_ok": tables_seq_ok,
        "figs_found": figs_found,
        "refs_found": refs_found,
        "refs_seq_ok": refs_seq_ok,
        "hash_pdf_sync": hash_pdf_sync,
        "hash_docx_sync": hash_docx_sync,
    }
    if missing_facts or not tables_seq_ok or figs_found != 5 or not refs_seq_ok or not hash_pdf_sync or not hash_docx_sync:
        report["blocking_issues"].append("GATE1_FACTS_FAILED")

    # ==================== GATE 2: DE-AI ====================
    banned_words = [
        "首先", "其次", "再次", "综上所述", "由此可见", "不难发现",
        "值得注意的是", "需要指出的是", "恰恰是", "不仅如此",
        "具有重要意义", "前景广阔", "未来可期", "深刻揭示了",
        "系统梳理", "综合运用", "不可或缺", "此案例印证了",
        "这提示我们", "专家认为", "研究表明", "业内普遍认为",
    ]
    fingerprint_hits = {}
    for w in banned_words:
        cnt = md.count(w)
        if cnt > 0:
            fingerprint_hits[w] = cnt

    # Heading meta-annotation brackets (excluding valid section numbers like （一） or （C 语言）)
    headings = re.findall(r"^#+\s+(.*)$", md, re.M)
    bad_heading_brackets = [h for h in headings if re.search(r"（[^一二三四五六七八九十]+(?:对应|评分|官方|要求|自查)[^）]*）", h)]

    # Bold count outside table rows
    prose_lines = [ln for ln in md.splitlines() if not ln.strip().startswith("|") and not ln.strip().startswith("#")]
    prose_text = "\n".join(prose_lines)
    bold_matches = re.findall(r"\*\*[^*\n]+\*\*", prose_text)

    # Burstiness: sentence length distribution in prose
    sentences = [s.strip() for s in re.split(r"[。！？!?]", prose_text) if len(s.strip()) >= 4]
    lens = [len(s) for s in sentences]
    std_len = round(statistics.stdev(lens), 2) if len(lens) > 1 else 0.0
    short_ratio = round(sum(1 for l in lens if l <= 24) / max(1, len(lens)), 3)

    # Intro vs Conclusion verbatim sentence overlap
    intro_part = md.split("# 一、")[0]
    concl_part = md.split("# 四、总结与展望")[1].split("# 参考资料")[0] if "# 四、总结与展望" in md else ""
    intro_sents = {s.strip() for s in re.split(r"[。！？]", intro_part) if len(s.strip()) >= 14}
    concl_sents = {s.strip() for s in re.split(r"[。！？]", concl_part) if len(s.strip()) >= 14}
    dup_intro_concl = sorted(intro_sents & concl_sents)

    report["gate2_deai"] = {
        "fingerprint_hits": fingerprint_hits,
        "bad_heading_brackets": bad_heading_brackets,
        "prose_bold_count": len(bold_matches),
        "prose_bold_per_page": round(len(bold_matches) / max(1, page_count), 2),
        "sentence_count": len(lens),
        "sentence_len_mean": round(statistics.mean(lens), 1) if lens else 0,
        "sentence_len_std": std_len,
        "short_sentence_ratio": short_ratio,
        "dup_intro_concl": dup_intro_concl,
    }
    if fingerprint_hits or bad_heading_brackets or dup_intro_concl:
        report["blocking_issues"].append("GATE2_DEAI_FAILED")

    # ==================== GATE 3: LAYOUT (PyMuPDF) ====================
    overflow_spans = []
    cell_collisions = []
    residual_hits = []
    page_numbers = []
    tofu_hits = []
    residual_re = re.compile(r"(^|\s)##\s|\*\*|\\textbf|\\texttt|TBD|TODO")

    # Clear old rendered PNGs
    for old in RENDER_DIR.glob("page-*.png"):
        old.unlink()

    if fitz is not None:
        for idx, page in enumerate(doc):
            pno = idx + 1
            # Render 110 DPI PNG for Visual Judge
            pix = page.get_pixmap(dpi=110)
            png_path = RENDER_DIR / f"page-{pno:02d}.png"
            pix.save(str(png_path))
            report["rendered_pages"].append(str(png_path))

            d = page.get_text("dict")
            bottom_tokens = []
            line_boxes = []
            for b in d["blocks"]:
                if b.get("type") != 0:
                    continue
                for line in b["lines"]:
                    line_txt = "".join(sp["text"] for sp in line["spans"])
                    if "\ufffd" in line_txt or "□" in line_txt:
                        tofu_hits.append({"page": pno, "text": line_txt[:80]})
                    if residual_re.search(line_txt):
                        residual_hits.append({"page": pno, "text": line_txt[:80]})
                    x0, y0, x1, y1 = line["bbox"]
                    if line_txt.strip() and y0 > 80 and y1 < 760:
                        line_boxes.append((x0, y0, x1, y1, line_txt.strip()))
                    # A4 width = 595.28pt, right margin 2.5cm = 70.87pt -> right text edge 524.4pt; allow xeCJK right-edge punctuation tolerance (<=534.0pt)
                    if x1 > 534.0:
                        overflow_spans.append({"page": pno, "x1": round(x1, 1), "text": line_txt[:60]})
                    if y0 > 760 and re.fullmatch(r"(\d+|[IVXLCDM]+)", line_txt.strip()):
                        bottom_tokens.append(line_txt.strip())

            # Detect horizontal text collisions on the same baseline (e.g. table column overflow into neighbor cell)
            # Skip single/two-char math limits (e.g. \sum_{m=1}^{M} where sigma & upper/lower limits share bbox)
            line_boxes.sort(key=lambda t: (round(t[1] / 3), t[0]))
            for i in range(len(line_boxes)):
                ax0, ay0, ax1, ay1, atxt = line_boxes[i]
                if len(atxt) <= 2:
                    continue
                for j in range(i + 1, len(line_boxes)):
                    bx0, by0, bx1, by1, btxt = line_boxes[j]
                    if by0 - ay0 > 4.0:
                        break
                    if len(btxt) <= 2:
                        continue
                    if min(ay1, by1) - max(ay0, by0) > 4.0 and ax1 > bx0 + 1.5 and bx0 > ax0 + 2.0:
                        cell_collisions.append({
                            "page": pno,
                            "overlap_pt": round(ax1 - bx0, 1),
                            "left": atxt[-24:],
                            "right": btxt[:24],
                        })

            page_numbers.append({"pdf_page": pno, "footer_token": bottom_tokens[0] if bottom_tokens else None})
        meta = doc.metadata or {}
    else:
        pdf_view = pdfium.PdfDocument(str(PDF_PATH))
        for idx in range(page_count):
            pno = idx + 1
            pil = pdf_view[idx].render(scale=110 / 72).to_pil()
            png_path = RENDER_DIR / f"page-{pno:02d}.png"
            pil.save(str(png_path))
            report["rendered_pages"].append(str(png_path))

            txt = page_texts[idx]
            lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
            for line_txt in lines:
                if "\ufffd" in line_txt or "□" in line_txt:
                    tofu_hits.append({"page": pno, "text": line_txt[:80]})
                if residual_re.search(line_txt):
                    residual_hits.append({"page": pno, "text": line_txt[:80]})
            last_tok = lines[-1] if lines and re.fullmatch(r"(\d+|[IVXLCDM]+)", lines[-1]) else None
            page_numbers.append({"pdf_page": pno, "footer_token": last_tok})
        pdf_view.close()
        raw_meta = reader.metadata or {}
        meta = {str(k).lstrip("/").lower(): str(v) for k, v in raw_meta.items()}

    cover_has_no_num = page_numbers[0]["footer_token"] is None
    toc_has_roman_i = len(page_numbers) > 1 and page_numbers[1]["footer_token"] == "I"
    body_nums = [int(x["footer_token"]) if (x["footer_token"] and x["footer_token"].isdigit()) else None for x in page_numbers[2:]]
    body_nums_continuous = body_nums == list(range(1, len(body_nums) + 1))

    # Verify TOC page numbers against actual section pages (PDF idx 0=cover, 1=TOC(I), 2=body p.1 -> idx = toc_pno + 1)
    toc_text = page_texts[1] if len(page_texts) > 1 else ""
    toc_entries = re.findall(
        r"(作品简介|一、项目概述|二、技术方案|三、项目计划|四、总结与展望|参考资料|附录[^\.\n]+?|（[一二三四]）[^\.\n]+?)\s*(?:\.\s*){2,}(\d+)",
        toc_text,
    )
    toc_mismatches = []
    for title, toc_pno_str in toc_entries:
        toc_pno = int(toc_pno_str)
        actual_pdf_idx = toc_pno + 1  # body page 1 is PDF index 2
        probe = title.strip()[:6]
        if actual_pdf_idx >= len(page_texts) or probe not in page_texts[actual_pdf_idx]:
            toc_mismatches.append({"title": title.strip(), "toc_page": toc_pno})

    meta_str = json.dumps(meta, ensure_ascii=False)
    meta_clean = not any(k in meta_str.lower() for k in ("xetex", "xelatex", "texlive", "miktex", "latex"))

    report["gate3_layout"] = {
        "cover_has_no_num": cover_has_no_num,
        "toc_has_roman_i": toc_has_roman_i,
        "body_nums_continuous": body_nums_continuous,
        "overflow_spans": overflow_spans,
        "cell_collisions": cell_collisions,
        "residual_hits": residual_hits,
        "tofu_hits": tofu_hits,
        "toc_entries_checked": len(toc_entries),
        "toc_mismatches": toc_mismatches,
        "meta_clean": meta_clean,
        "metadata": meta,
    }
    if (not cover_has_no_num or not toc_has_roman_i or not body_nums_continuous
            or overflow_spans or cell_collisions or residual_hits or tofu_hits
            or len(toc_entries) < 7 or toc_mismatches or not meta_clean):
        report["blocking_issues"].append("GATE3_LAYOUT_FAILED")

    # ==================== GATE 5: RUBRIC & ANONYMITY ====================
    anon_pat = re.compile(r"njtech|南京工业|南工大|马其瑞|muqiuri|孙雨瑶|居欣月|dreamlast|高三\(7\)|陈明远", re.I)
    anon_hits = anon_pat.findall(md + "\n" + full_pdf_text + "\n" + meta_str)
    rubric_keywords = [
        "题材创新", "解决方案创新", "体验设计创新", "商业及社会效益",
        "架构设计", "程序复杂度", "技术深度", "程序性能", "软件过程", "软件质量",
    ]
    missing_rubric = [k for k in rubric_keywords if k not in md]

    report["gate5_rubric_anonymity"] = {
        "anonymity_hits": anon_hits,
        "missing_rubric": missing_rubric,
    }
    if anon_hits or missing_rubric:
        report["blocking_issues"].append("GATE5_RUBRIC_OR_ANONYMITY_FAILED")

    out_json = RENDER_DIR / "audit_five_gates.json"
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report["blocking_issues"]:
        sys.exit(2)


if __name__ == "__main__":
    run_audit()
