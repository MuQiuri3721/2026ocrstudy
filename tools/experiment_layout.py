"""实验 1：把现有流水线切出来的题块画回原图，直观看它在真题上错在哪。"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("OCR_PROVIDER", "rapidocr")
os.environ.setdefault("MINERU_ENABLED", "0")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ai-service"))

from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from app.pipelines.orchestrator import get_default_pipeline  # noqa: E402

COLORS = [(214, 40, 40), (33, 118, 210), (20, 140, 90), (176, 90, 20), (120, 60, 160)]


def draw(image_path: Path, questions: list[dict], out_path: Path) -> None:
    img = Image.open(image_path).convert("RGB")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("C:/Windows/Fonts/msyh.ttc", 34)
    except Exception:
        font = ImageFont.load_default()

    for index, question in enumerate(questions):
        bbox = question.get("bbox")
        if not bbox or question.get("bboxCoord") != "processed":
            continue
        x1, y1, x2, y2 = [float(v) for v in bbox]
        color = COLORS[index % len(COLORS)]
        draw.rectangle([x1, y1, x2, y2], outline=color, width=5)
        draw.text((x1 + 8, max(0, y1 - 40)), f"{question.get('qid')}", fill=color, font=font)

    img.save(out_path)
    print(f"saved {out_path} ({len(questions)} questions)")


def main() -> int:
    target = Path(sys.argv[1])
    mode = sys.argv[2] if len(sys.argv) > 2 else "fast"
    out_dir = ROOT / "docs" / "experiments"
    out_dir.mkdir(parents=True, exist_ok=True)

    pipeline = get_default_pipeline()
    out = pipeline.run({"filePath": str(target), "subject": "math_high", "parseMode": mode, "pageRange": "1"})
    questions = out["result"]["questions"]

    rows = []
    for index, question in enumerate(questions):
        rows.append({
            "qid": question.get("qid"),
            "bbox": question.get("bbox"),
            "mark": question.get("markType"),
            "stem": question.get("stem", "")[:60],
            "answer": (question.get("answerText") or "")[:40],
        })
    print(json.dumps(rows, ensure_ascii=False, indent=2))

    suffix = "_fast" if mode == "fast" else "_precise"
    draw(target, questions, out_dir / f"{target.stem}{suffix}.png")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
