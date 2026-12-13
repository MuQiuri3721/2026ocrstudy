import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ai-service"))

from app.pipelines import structure as S
from app.pipelines.ocr_adapter import run_ocr
from app.pipelines.preprocess import preprocess

path = sys.argv[1]
img, meta = preprocess(path)
lines = run_ocr(img, meta)
questions = S.group_into_questions(lines, meta["width"])
for question in questions[:2]:
    cluster = question.get("_lines") or []
    print("QID", question.get("qid"), "lines:", len(cluster))
    for line in cluster:
        print(f"   y1={line.y1:.0f} y2={line.y2:.0f} x1={line.x1:.0f} h={line.height:.0f} :: {line.text[:44]}")
    print("   answer:", (question.get("answer") or "")[:60])
