"""直接调用解析流水线，检查手写卷的处理结果。"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

os.environ.setdefault("OCR_PROVIDER", "rapidocr")
os.environ.setdefault("MINERU_ENABLED", "0")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "ai-service"))

from app.pipelines.orchestrator import get_default_pipeline  # noqa: E402


def main() -> None:
    target = sys.argv[1] if len(sys.argv) > 1 else "samples/papers/H01_handwritten.png"
    mode = sys.argv[2] if len(sys.argv) > 2 else "fast"
    pipeline = get_default_pipeline()
    payload = {"filePath": target, "subject": "math_high", "parseMode": mode, "pageRange": "1"}
    out = pipeline.run(payload)
    result = out["result"]
    print(json.dumps({
        "status": out["status"],
        "ocrProvider": result["ocrProvider"],
        "questions": [
            {
                "qid": q["qid"],
                "mark": q["markType"],
                "score": q["score"],
                "conf": q["ocrConfidence"],
                "answerText": q["answerText"],
                "stem": q["stem"][:80],
            }
            for q in result["questions"]
        ],
        "analyses": [
            {"qid": a["qid"], "kp": a["kpCode"], "refused": a["isRefused"], "sim": a["minSupportSim"]}
            for a in result["analyses"]
        ],
        "summary": result["summary"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
