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


QUESTION_RE = re.compile(r"^\s*(\d{1,2})\s*[.、．]")
GAP_RATIO = 1.5
COLUMN_EDGE_RATIO = 0.42
COLUMN_MIN_LINES = 3


def detect_columns(lines: list[TextLine], page_width: float) -> list[tuple[float, float]]:
    """用 X 轴分布判断单栏/双栏，返回栏位区间。"""
    if not lines or page_width <= 0:
        return [(0.0, page_width)]

    left = [l for l in lines if l.center_x < page_width * COLUMN_EDGE_RATIO]
    right = [l for l in lines if l.center_x > page_width * (1 - COLUMN_EDGE_RATIO)]
    threshold = max(COLUMN_MIN_LINES, int(len(lines) * 0.25))

    if len(left) >= threshold and len(right) >= threshold:
        return [(0.0, page_width / 2), (page_width / 2, page_width)]
    return [(0.0, page_width)]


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


def group_into_questions(lines: list[TextLine], page_width: float) -> list[dict]:
    """把文本行聚合为题目块。

    先按纵向间距聚类，再按题号连续性判定新题起点；
    题号不递增的块（例如解答步骤里的 "1."）会并入上一题，避免误切。
    """
    questions: list[dict] = []
    columns = detect_columns(lines, page_width)

    for index, (x_min, x_max) in enumerate(columns):
        column_lines = [l for l in lines if x_min <= l.center_x < x_max]
        if not column_lines:
            continue

        last_number = 0
        for cluster in _cluster_by_gap(column_lines):
            match = QUESTION_RE.match(cluster[0].text)
            number = int(match.group(1)) if match else None
            is_new = number is not None and number > last_number

            if is_new or not questions:
                last_number = number if is_new else last_number
                questions.append(
                    {
                        "qid": f"Q{number}" if number is not None else f"Q{len(questions) + 1}",
                        "column": index,
                        "bbox": _bbox(cluster),
                        "text": "\n".join(l.text for l in cluster),
                        "confidence": round(
                            sum(l.confidence for l in cluster) / len(cluster), 3
                        ),
                    }
                )
            else:
                target = questions[-1]
                target["bbox"] = _bbox(
                    [
                        TextLine("", *target["bbox"]),
                        *cluster,
                    ]
                )
                target["text"] = target["text"] + "\n" + "\n".join(l.text for l in cluster)

    return questions
