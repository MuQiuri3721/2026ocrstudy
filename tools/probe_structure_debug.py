"""打印单页文本行的几何信息与「是否判定为作答」，用于定位题干/作答切分问题。"""
from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "ai-service"))

from app.pipelines import structure  # noqa: E402
from app.pipelines.ocr_adapter import OcrBlock  # noqa: E402,F401


def main() -> None:
    image = sys.argv[1] if len(sys.argv) > 1 else "data/samples/papers/H01_handwritten.png"
    from app.pipelines.ocr_adapter import build_configured_adapter

    path = Path(image)
    if not path.is_absolute():
        path = PROJECT_ROOT / image
    adapter = build_configured_adapter("rapidocr")
    blocks = adapter.parse(str(path)).blocks
    lines = [
        structure.TextLine(
            text=b.text,
            x1=b.bbox[0], y1=b.bbox[1], x2=b.bbox[2], y2=b.bbox[3],
            confidence=b.confidence,
        )
        for b in blocks
    ]
    lines.sort(key=lambda l: (l.y1, l.x1))
    print(f"lines={len(lines)}")
    for line in lines:
        print(
            f"  y={line.y1:7.1f} x1={line.x1:7.1f} h={line.height:5.1f} "
            f"cx={line.center_x:7.1f} text={line.text[:40]!r}"
        )
    clusters = structure._cluster_by_gap(lines)
    print(f"\nclusters={len(clusters)}")
    for index, cluster in enumerate(clusters):
        print(f"  C{index}: lines={len(cluster)} top={cluster[0].text[:30]!r}")
    questions = structure.group_into_questions(lines, 1000.0)
    print("\nquestions:")
    for q in questions:
        print(f"  {q['qid']} answer={q.get('answer')!r}")
        print(f"     stem={q['text']!r}")


if __name__ == "__main__":
    main()
