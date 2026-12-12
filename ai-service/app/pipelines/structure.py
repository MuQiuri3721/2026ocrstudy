import re
from dataclasses import dataclass


@dataclass(frozen=True)
class TextLine:
    """OCR 返回的一行文本及其坐标（左上、右下）。"""

    text: str
    x1: float
    y1: float
    x2: float
    y2: float
    confidence: float = 1.0

    @property
    def center_x(self) -> float:
        return (self.x1 + self.x2) / 2

    @property
    def height(self) -> float:
        return max(1.0, self.y2 - self.y1)


QUESTION_RE = re.compile(
    r"^\s*(?:第\s*(\d{1,2})\s*题\s*[.、．:：]?|(\d{1,2})\s*[.、．]|[（(]\s*(\d{1,2})\s*[）)])"
)
GAP_RATIO = 1.5
COLUMN_EDGE_RATIO = 0.42
COLUMN_MIN_LINES = 3

SINGLE_COLUMN = "single_column"
DOUBLE_COLUMN = "double_column"


def question_number(text: str) -> int | None:
    match = QUESTION_RE.match(text)
    if not match:
        return None
    for group in match.groups():
        if group:
            return int(group)
    return None


def detect_columns(lines: list[TextLine], page_width: float) -> list[tuple[float, float]]:
    """用 X 轴投影判断单栏/双栏，返回栏位区间。"""
    if not lines or page_width <= 0:
        return [(0.0, page_width)]

    left = [l for l in lines if l.center_x < page_width * COLUMN_EDGE_RATIO]
    right = [l for l in lines if l.center_x > page_width * (1 - COLUMN_EDGE_RATIO)]
    threshold = max(COLUMN_MIN_LINES, int(len(lines) * 0.25))

    if len(left) >= threshold and len(right) >= threshold:
        return [(0.0, page_width / 2), (page_width / 2, page_width)]
    return [(0.0, page_width)]


def detect_layout(lines: list[TextLine], page_width: float) -> str:
    return DOUBLE_COLUMN if len(detect_columns(lines, page_width)) == 2 else SINGLE_COLUMN


def _cluster_by_gap(lines: list[TextLine], gap_ratio: float = GAP_RATIO) -> list[list[TextLine]]:
    clusters: list[list[TextLine]] = []
    current: list[TextLine] = []
    last_bottom: float | None = None

    for line in sorted(lines, key=lambda l: (l.y1, l.x1)):
        if current and last_bottom is not None and (line.y1 - last_bottom) > gap_ratio * line.height:
            clusters.append(current)
            current = []
        current.append(line)
        last_bottom = line.y2

    if current:
        clusters.append(current)
    return clusters


def _bbox(lines: list[TextLine]) -> list[float]:
    return [
        min(l.x1 for l in lines),
        min(l.y1 for l in lines),
        max(l.x2 for l in lines),
        max(l.y2 for l in lines),
    ]


def _merge_bbox(left: list[float], right: list[float]) -> list[float]:
    return [min(left[0], right[0]), min(left[1], right[1]), max(left[2], right[2]), max(left[3], right[3])]


CONTINUATION_PREFIXES = ("所以", "因此", "从而", "即", "故", "则", "另", "又", "且", "由题意", "因为")


def _is_answer_line(line: TextLine, stem_left: float, stem_height: float) -> bool:
    """判断某一行是「学生作答」而不是题干续行。

    可观测信号：作答通常相对题号行左缩进（≥0.8 字高）、字号不小于印刷题干，
    且不以「所以/因此/故」这类解题连接词开头（那更可能是解答步骤的续行）。
    带题号的行一定是题干或步骤，直接排除。
    """
    if question_number(line.text) is not None:
        return False
    if line.text.strip().startswith(CONTINUATION_PREFIXES):
        return False
    if line.x1 - stem_left < 0.8 * line.height:
        return False
    return line.height >= 0.95 * stem_height


def group_into_questions(lines: list[TextLine], page_width: float) -> list[dict]:
    """把文本行聚合为题目块。

    先按纵向间距聚类，再按题号连续性判定新题起点；题号不递增的块
    （例如解答步骤里的「1.」）会并入上一题。题号在跨栏时保持递增，
    避免右栏顶部的步骤号被误判为新题。

    首个题号出现之前的行（标题、姓名学号、说明）归入 `preamble`，
    不再被错误地当成第一题。
    """
    questions: list[dict] = []
    preamble: list[TextLine] = []
    last_number = 0

    for index, (x_min, x_max) in enumerate(detect_columns(lines, page_width)):
        column_lines = [l for l in lines if x_min <= l.center_x < x_max]
        if not column_lines:
            continue

        for cluster in _cluster_by_gap(column_lines):
            number = question_number(cluster[0].text)
            is_new = number is not None and number > last_number

            if is_new:
                last_number = number
                questions.append(
                    {
                        "qid": f"Q{number}",
                        "column": index,
                        "bbox": _bbox(cluster),
                        "text": "\n".join(l.text for l in cluster),
                        "answer": "",
                        "confidence": round(sum(l.confidence for l in cluster) / len(cluster), 3),
                    }
                )
                _split_answer(questions[-1], cluster)
            elif questions:
                target = questions[-1]
                target["bbox"] = _merge_bbox(target["bbox"], _bbox(cluster))
                target["text"] = target["text"] + "\n" + "\n".join(l.text for l in cluster)
                _split_answer(target, cluster)
            else:
                preamble.extend(cluster)

    if questions and preamble:
        questions[0]["preamble"] = "\n".join(l.text for l in preamble)
    return questions


def _split_answer(question: dict, cluster: list[TextLine]) -> None:
    """把簇里符合「作答特征」的行从题干挪到 answer。"""
    if not cluster:
        return
    stem_lines = cluster
    stem_left = min(l.x1 for l in stem_lines)
    heights = sorted(l.height for l in stem_lines)
    stem_height = heights[len(heights) // 2]
    answers = [l.text for l in cluster[1:] if _is_answer_line(l, stem_left, stem_height)]
    if not answers:
        return
    kept = [cluster[0].text] + [
        l.text for l in cluster[1:] if not _is_answer_line(l, stem_left, stem_height)
    ]
    question["text"] = "\n".join(kept)
    question["answer"] = (question.get("answer") or "") + "\n".join(answers)


def analyze_page(lines: list[TextLine], page_width: float) -> dict:
    """页面级分析：返回版式类型与题目块。"""
    layout = detect_layout(lines, page_width)
    questions = group_into_questions(lines, page_width)
    return {"layout": layout, "questions": questions}
