from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

DEFAULT_DPI = 200


@dataclass
class PdfPage:
    page_no: int
    image: np.ndarray
    text: str


def parse_page_range(spec: str | None, total_pages: int) -> list[int]:
    """解析 '1-3,5' 形式的页码范围，返回 1-based 页码列表。"""
    if total_pages <= 0:
        return []
    if spec is None or not spec.strip():
        return list(range(1, total_pages + 1))

    pages: list[int] = []
    for part in spec.split(","):
        chunk = part.strip()
        if not chunk:
            continue
        try:
            if "-" in chunk:
                start_text, end_text = chunk.split("-", 1)
                start, end = int(start_text.strip()), int(end_text.strip())
            else:
                start = end = int(chunk)
        except ValueError:
            continue
        if start > end:
            start, end = end, start
        start = max(1, start)
        end = min(total_pages, end)
        if start > end:
            continue
        for page in range(start, end + 1):
            if page not in pages:
                pages.append(page)
    return sorted(pages)


def load_pdf(path: str | Path, dpi: int = DEFAULT_DPI, page_range: str | None = None) -> list[PdfPage]:
    """把 PDF 渲染为高清页图，并尽量提取文本层（无文本层时返回空串）。"""
    import pypdfium2 as pdfium
    from pypdf import PdfReader

    document = pdfium.PdfDocument(str(path))
    try:
        try:
            reader = PdfReader(str(path))
        except Exception:
            reader = None
        total = len(document)
        pages = parse_page_range(page_range, total)

        scale = dpi / 72.0
        result: list[PdfPage] = []
        for page_no in pages:
            bitmap = document[page_no - 1].render(scale=scale)
            image = cv2.cvtColor(np.array(bitmap.to_pil().convert("RGB")), cv2.COLOR_RGB2BGR)
            try:
                text = (reader.pages[page_no - 1].extract_text() or "") if reader is not None else ""
            except Exception:
                text = ""
            result.append(PdfPage(page_no=page_no, image=image, text=text))
        return result
    finally:
        document.close()
