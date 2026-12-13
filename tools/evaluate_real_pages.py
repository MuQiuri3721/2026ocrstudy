"""在多页真实试卷上评估当前启发式切分，并画出题块。"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("OCR_PROVIDER", "rapidocr")
os.environ.setdefault("MINERU_ENABLED", "0")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ai-service"))

import numpy as np  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from app.pipelines.ocr_adapter import RapidOcrAdapter  # noqa: E402
from app.pipelines.structure import TextLine, analyze_page  # noqa: E402

PAGES = ROOT / "data" / "samples" / "papers" / "real_exams"
OUT = ROOT / "docs" / "experiments"


def draw(image_path: Path, page: dict, out_path: Path) -> None:
    img = Image.open(image_path).convert("RGB")
    painter = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 30)
    except Exception:
        font = ImageFont.load_default()
    for index, question in enumerate(page["questions"]):
        x1, y1, x2, y2 = question["bbox"]
        painter.rectangle([x1, y1, x2, y2], outline=(214, 40, 40), width=4)
        painter.text((x1 + 4, max(0, y1 - 34)), question["qid"], fill=(214, 40, 40), font=font)
    img.save(out_path)


def main() -> int:
    adapter = RapidOcrAdapter()
    summary = []
    for path in sorted(PAGES.glob("R0*.png")):
        image = np.array(Image.open(path).convert("RGB"))
        result = adapter.parse(str(path))
        lines = [TextLine(b.text, *b.bbox, confidence=b.confidence) for b in result.blocks]
        page = analyze_page(lines, page_width=image.shape[1])
        draw(path, page, OUT / f"{path.stem}_boxes.png")
        row = {
            "page": path.name,
            "size": f"{image.shape[1]}x{image.shape[0]}",
            "blocks": len(lines),
            "layout": page["layout"],
            "questions": len(page["questions"]),
            "qids": [q["qid"] for q in page["questions"]][:12],
        }
        summary.append(row)
        print(json.dumps(row, ensure_ascii=False))

    (OUT / "real_pages_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
