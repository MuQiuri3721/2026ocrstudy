"""一次性补丁：把作答文本接入结果、扩大批改痕迹检测框。"""
from __future__ import annotations

from pathlib import Path

PATH = Path(r"C:\Users\Cypress\2026ocrstudy\ocrstudy\ai-service\app\pipelines\orchestrator.py")

OLD_BOXES = '            QuestionBox(item_q["qid"], *[int(v) for v in item_q["bbox"]])\n'
NEW_BOXES = (
    '            QuestionBox(\n'
    '                item_q["qid"],\n'
    '                *_expand_box(item_q["bbox"], pre.masked.shape[1], pre.masked.shape[0]),\n'
    '            )\n'
)

OLD_ANSWER = '                "answerText": None,\n'
NEW_ANSWER = '                "answerText": question.get("answer") or None,\n'

HELPER = '''

def _expand_box(bbox, page_width: int, page_height: int) -> tuple[int, int, int, int]:
    """批改痕迹常画在题目框右侧或下方，检测时向外扩一圈，避免红勾红叉落在框外。"""
    x1, y1, x2, y2 = (float(v) for v in bbox)
    pad_x = page_width * 0.08
    pad_y = page_height * 0.06
    return (
        max(0, int(x1 - pad_x)),
        max(0, int(y1)),
        min(page_width, int(x2 + pad_x)),
        min(page_height, int(y2 + pad_y)),
    )

'''

def main() -> None:
    text = PATH.read_text(encoding="utf-8")
    assert OLD_BOXES in text, "boxes block not found"
    text = text.replace(OLD_BOXES, NEW_BOXES)
    assert OLD_ANSWER in text, "answerText not found"
    text = text.replace(OLD_ANSWER, NEW_ANSWER)
    anchor = "\ndef _mark_type(mark: str | None) -> str:"
    assert anchor in text
    text = text.replace(anchor, HELPER + "\ndef _mark_type(mark: str | None) -> str:")
    PATH.write_text(text, encoding="utf-8")
    print("patched ok")


if __name__ == "__main__":
    main()
