"""打印 OCR 原始行与结构化结果，定位切题失败的环节。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("OCR_PROVIDER", "rapidocr")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ai-service"))

from app.pipelines.orchestrator import get_default_pipeline  # noqa: E402
from app.pipelines.preprocess import preprocess  # noqa: E402
from app.pipelines.structure import TextLine, analyze_page  # noqa: E402


def main() -> None:
    target = sys.argv[1]
    pipeline = get_default_pipeline()
    pages = pipeline._load_pages(target, "1")
    page_no, image = pages[0]
    pre = preprocess(image, do_warp=False)
    parsed = pipeline.adapter.parse_image(pre.masked, page_no=page_no)
    blocks = list(parsed.blocks)
    print(f"blocks={len(blocks)} width={pre.masked.shape[1]}")
    for b in blocks[:40]:
        print(f"  {b.bbox} conf={b.confidence:.2f} {b.text[:60]!r}")
    lines = [TextLine(b.text, *b.bbox, confidence=b.confidence) for b in blocks]
    page = analyze_page(lines, page_width=pre.masked.shape[1])
    print(f"layout={page['layout']} questions={len(page['questions'])}")
    for q in page["questions"]:
        print(f"  {q['qid']} {q['bbox']} {q['text'][:60]!r}")


if __name__ == "__main__":
    main()
