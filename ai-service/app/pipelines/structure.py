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
    vlm_candidate: str | None = None
    ocr_raw_text: str | None = None
    needs_review: bool = False
    review_reason: str | None = None
    vlm_edit_ratio: float | None = None
    # 公式块/公式引擎给出的 LaTeX 表达（透传自 OcrBlock.latex）
    latex: str | None = None

    @property
    def center_x(self) -> float:
        return (self.x1 + self.x2) / 2

    @property
    def height(self) -> float:
        return max(1.0, self.y2 - self.y1)


# ---------- 题号正则：阿拉伯 / 中文 / 罗马 三种 ----------
_ARABIC_Q_RE = re.compile(
    r"^\s*(?:第\s*(\d{1,2})\s*题\s*[.、．:：]?|(\d{1,2})\s*[.、．\)]|[（(]\s*(\d{1,2})\s*[）)])"
)
_CHINESE_DIGIT = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6,
                  "七": 7, "八": 8, "九": 9, "十": 10, "十一": 11, "十二": 12}
_CN_Q_RE = re.compile(r"^\s*([一二三四五六七八九十]{1,3})\s*[.、．:：]")
_ROMAN_MAP = {"Ⅰ": 1, "Ⅱ": 2, "Ⅲ": 3, "Ⅳ": 4, "Ⅴ": 5,
              "Ⅵ": 6, "Ⅶ": 7, "Ⅷ": 8, "Ⅸ": 9, "Ⅹ": 10,
              "I": 1, "II": 2, "III": 3, "IV": 4, "V": 5}
_ROMAN_Q_RE = re.compile(r"^\s*([Ⅰ-ⅩIVX]+)\s*[.、．:：]")

GAP_RATIO = 1.5
MIN_Q_GAP_RATIO = 0.5
COLUMN_EDGE_RATIO = 0.42
COLUMN_MIN_LINES = 3

SINGLE_COLUMN = "single_column"
DOUBLE_COLUMN = "double_column"

# 页眉标题关键字：不含题号但含这些词的 cluster → 跳过（不生成题目也不进 preamble）
_HEADER_TITLE_KEYWORDS = (
    "学年", "学期", "随堂检测", "期中考试", "期末考试",
    "模拟", "联考",
)


_SECTION_HEADER_RE = re.compile(
    r"^\s*[一二三四五六七八九十]+\s*[、.．]\s*"
    r"(?:选择题|填空题|解答题|计算题|证明题|判断题|简答题|阅读|作文|实验题|作图题|本题|本大题|每小题)"
)


def question_number(text: str) -> int | None:
    # 「二、填空题」「九、阅读短文」是分区标题，不是第 2 题 / 第 9 题；
    # 不排除的话整段会被吞进一个题块。
    if text and _SECTION_HEADER_RE.match(text):
        return None
    """从一行文本首提取题号（阿拉伯 / 中文 / 罗马数字）。"""
    if not text:
        return None
    m = _ARABIC_Q_RE.match(text)
    if m:
        for g in m.groups():
            if g:
                return int(g)
    m = _CN_Q_RE.match(text)
    if m and m.group(1) in _CHINESE_DIGIT:
        return _CHINESE_DIGIT[m.group(1)]
    m = _ROMAN_Q_RE.match(text)
    if m and m.group(1) in _ROMAN_MAP:
        return _ROMAN_MAP[m.group(1)]
    return None


def _split_cluster_by_question(cluster: list[TextLine], gap_ratio: float = MIN_Q_GAP_RATIO) -> list[list[TextLine]]:
    """对单一 cluster 做二次切分：如果内部某行突然出现新题号且间距够，
    说明是两道大题被 OCR 粘在一起（大题间距小、步骤号又容易误入）。"""
    if len(cluster) <= 1:
        return [cluster]
    pieces: list[list[TextLine]] = [[cluster[0]]]
    last_num = next(
        (question_number(line.text) for line in cluster if question_number(line.text) is not None),
        None,
    )
    last_bottom = cluster[0].y2
    for line in cluster[1:]:
        current_num = question_number(line.text)
        gap_ok = last_bottom is None or (line.y1 - last_bottom) >= gap_ratio * line.height
        if current_num is not None and current_num > 0 and gap_ok and last_num is not None and current_num != last_num:
            pieces.append([line])
        else:
            pieces[-1].append(line)
        last_bottom = line.y2
        if current_num is not None:
            last_num = current_num
    return [p for p in pieces if p] if len(pieces) > 1 else [cluster]


def detect_columns(lines: list[TextLine], page_width: float) -> list[tuple[float, float]]:
    """按 X 投影找真正的栏间空白（gutter），找不到就按单栏处理。

    旧实现只看左右边缘是否各自有 25% 的行，选项 A/B/C/D 横向铺满 + 页边手写
    时会被误判成双栏，整页题号都切不出来。现在要求：中间存在一条真正没有字
    覆盖的竖向空白，且两侧行数都够，才算双栏。
    """
    if not lines or page_width <= 0:
        return [(0.0, page_width)]

    bins = 200
    cover = [0] * bins
    for line in lines:
        start = max(0, int(line.x1 / page_width * bins))
        end = min(bins - 1, int(line.x2 / page_width * bins))
        for index in range(start, end + 1):
            cover[index] += 1

    empty_threshold = max(1, int(len(lines) * 0.02))
    min_side = max(3, int(len(lines) * 0.15))

    best: tuple[int, float] | None = None
    index = 0
    while index < bins:
        if cover[index] > empty_threshold:
            index += 1
            continue
        end = index
        while end < bins and cover[end] <= empty_threshold:
            end += 1
        gap_left = index / bins * page_width
        gap_right = end / bins * page_width
        gap_width_ratio = (gap_right - gap_left) / page_width
        gap_center_ratio = ((gap_left + gap_right) / 2) / page_width
        if 0.02 <= gap_width_ratio <= 0.18 and 0.25 <= gap_center_ratio <= 0.75:
            middle = (gap_left + gap_right) / 2
            left = [line for line in lines if line.center_x < middle]
            right = [line for line in lines if line.center_x >= middle]
            if len(left) >= min_side and len(right) >= min_side:
                score = min(len(left), len(right))
                if best is None or score > best[0]:
                    best = (score, middle)
        index = end

    if best is not None:
        middle = best[1]
        return [(0.0, middle), (middle, page_width)]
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
        min(l.x1 for l in lines), min(l.y1 for l in lines),
        max(l.x2 for l in lines), max(l.y2 for l in lines),
    ]


def _merge_bbox(left: list[float], right: list[float]) -> list[float]:
    return [min(left[0], right[0]), min(left[1], right[1]), max(left[2], right[2]), max(left[3], right[3])]


CONTINUATION_PREFIXES = ("所以", "因此", "从而", "即", "故", "则", "另", "又", "且", "由题意", "因为")


def _is_answer_line(line: TextLine, stem_left: float, stem_height: float) -> bool:
    """判断某一行是学生作答而不是题干续行。"""
    if question_number(line.text) is not None:
        return False
    if line.text.strip().startswith(CONTINUATION_PREFIXES):
        return False
    if line.x1 - stem_left < 0.5 * min(stem_height, line.height):
        return False
    return line.height >= 0.9 * stem_height




def _split_by_gap(cluster: list[TextLine]) -> list[TextLine]:
    """按最大行距把题干与作答分开；仅在切分后仍像作答时启用。"""
    if len(cluster) < 3:
        return []
    gaps = []
    for index in range(len(cluster) - 1):
        gap = cluster[index + 1].y1 - cluster[index].y2
        gaps.append((gap, index))
    gaps.sort(reverse=True)
    biggest, cut = gaps[0]
    others = sorted(gap for gap, _ in gaps[1:])
    median = others[len(others) // 2] if others else 0.0
    if median <= 0 or biggest < 1.35 * median:
        return []
    tail = cluster[cut + 1 :]
    if len(tail) > 3:
        return []
    span = max(l.y2 for l in cluster) - min(l.y1 for l in cluster)
    tail_span = max(l.y2 for l in tail) - min(l.y1 for l in tail)
    if span <= 0 or tail_span > 0.6 * span:
        return []
    if question_number(tail[0].text) is not None:
        return []
    return tail


_REVIEW_PRIORITY = {
    "vlm_conflict": 4,
    "vlm_formula_conflict": 3,
    "vlm_failed": 2,
    "low_confidence": 1,
}


def _append_text(existing: str | None, addition: str | None) -> str | None:
    if not addition:
        return existing
    if not existing:
        return addition
    return f"{existing}\n{addition}"


def _merge_review_meta(question: dict, stem_lines: list[TextLine], answer_lines: list[TextLine]) -> None:
    """把行级 OCR 原文、VLM 候选文本及冲突标记聚合到题目字典上，供人工双候选校对使用。"""
    if stem_lines:
        if any(l.vlm_candidate for l in stem_lines):
            vlm_stem = "\n".join((l.vlm_candidate or l.text) for l in stem_lines)
            question["vlm_candidate_stem"] = _append_text(question.get("vlm_candidate_stem"), vlm_stem)
        elif question.get("vlm_candidate_stem"):
            # 前面已经有某行携带 VLM 候选时，续行文本也要拼进候选版本，避免丢失后半段题干
            question["vlm_candidate_stem"] = _append_text(
                question.get("vlm_candidate_stem"), "\n".join(l.text for l in stem_lines)
            )
        if any(l.ocr_raw_text for l in stem_lines):
            raw_stem = "\n".join((l.ocr_raw_text or l.text) for l in stem_lines)
            question["original_stem"] = _append_text(question.get("original_stem"), raw_stem)
        elif question.get("original_stem"):
            question["original_stem"] = _append_text(
                question.get("original_stem"), "\n".join(l.text for l in stem_lines)
            )

    if answer_lines:
        if any(l.vlm_candidate for l in answer_lines):
            vlm_ans = "\n".join((l.vlm_candidate or l.text) for l in answer_lines)
            question["vlm_candidate_answer"] = _append_text(question.get("vlm_candidate_answer"), vlm_ans)
        elif question.get("vlm_candidate_answer"):
            question["vlm_candidate_answer"] = _append_text(
                question.get("vlm_candidate_answer"), "\n".join(l.text for l in answer_lines)
            )
        if any(l.ocr_raw_text for l in answer_lines):
            raw_ans = "\n".join((l.ocr_raw_text or l.text) for l in answer_lines)
            question["original_answer"] = _append_text(question.get("original_answer"), raw_ans)
        elif question.get("original_answer"):
            question["original_answer"] = _append_text(
                question.get("original_answer"), "\n".join(l.text for l in answer_lines)
            )

    for line in (*stem_lines, *answer_lines):
        if line.needs_review:
            question["needs_review"] = True
        if line.review_reason:
            cur_reason = question.get("review_reason")
            if _REVIEW_PRIORITY.get(line.review_reason, 0) >= _REVIEW_PRIORITY.get(cur_reason or "", 0):
                question["review_reason"] = line.review_reason
        if line.vlm_edit_ratio is not None:
            prev_ratio = question.get("vlm_edit_ratio")
            question["vlm_edit_ratio"] = (
                line.vlm_edit_ratio if prev_ratio is None else max(prev_ratio, line.vlm_edit_ratio)
            )


def _split_answer(
    question: dict,
    cluster: list[TextLine],
    allow_first: bool = False,
    stem_left_override: float | None = None,
) -> str:
    import os
    if os.environ.get("SPLIT_DEBUG"):
        print("[split]", [(round(l.x1), round(l.y1), round(l.height), l.text[:18]) for l in cluster], flush=True)

    """把簇里符合「作答特征」的行从题干挪到 answer，返回应保留在题干的行文本。

    allow_first=True 时连首行也参与判定：作答常因行距被切到独立的 sub-cluster，
    这种簇只有一行，若仍按「首行必是题干」处理，作答就会粘回题干（历史 bug）。
    """
    if not cluster:
        return ""
    stem_left = stem_left_override if stem_left_override is not None else min(l.x1 for l in cluster)
    right_margin = max(l.x2 for l in cluster)
    heights = sorted(l.height for l in cluster)
    stem_height = heights[len(heights) // 2]
    # 页边密封线之类的孤立字符：靠右到内容区 80% 以外，既不是题干也不是作答，直接丢弃
    margin_ids = {id(l) for l in cluster if l.x1 > 0.8 * right_margin and len(l.text.strip()) <= 3}
    candidates = cluster if allow_first else cluster[1:]
    answer_lines = [
        l for l in candidates
        if id(l) not in margin_ids and _is_answer_line(l, stem_left, stem_height)
    ]
    if not answer_lines and not margin_ids:
        # 退化作答切分：题干与作答之间往往有明显行距，按最大行距切一次
        gap_lines = _split_by_gap(cluster)
        if gap_lines:
            answer_ids = {id(l) for l in gap_lines}
            stem_lines = [l for l in cluster if id(l) not in answer_ids]
            moved = "\n".join(l.text for l in gap_lines)
            question["answer"] = (question.get("answer") or "") + ("\n" if question.get("answer") else "") + moved
            _merge_review_meta(question, stem_lines, gap_lines)
            return "\n".join(l.text for l in stem_lines)
        _merge_review_meta(question, cluster, [])
        return "\n".join(l.text for l in cluster)
    answer_ids = {id(l) for l in answer_lines}
    stem_lines = [l for l in cluster if id(l) not in answer_ids and id(l) not in margin_ids]
    kept = [l.text for l in stem_lines]
    moved = "\n".join(l.text for l in answer_lines)
    if moved:
        question["answer"] = (question.get("answer") or "") + ("\n" if question.get("answer") else "") + moved
    _merge_review_meta(question, stem_lines, answer_lines)
    return "\n".join(kept)


_NUMBER_LEFT_RATIO = 0.18   # 题号行左边界不超过页宽 18%
_MAX_NUMBER_GAP = 6         # 允许题号跳跃（如 15 -> 16 正常，缺 1~5 个也接受）


def _numbered_segments(
    lines: list[TextLine],
    page_width: float,
    col_x_min: float = 0.0,
) -> list[list[TextLine]]:
    """按「题号序列」切题：题号递增即为新题，不再依赖行距。

    真实试卷里 11 与 12 常常只差 20px，行距判据完全失效；而题号本身是强信号。
    返回按题号切好的段（首段包含页眉 preamble，交给调用方剥离）。
    """
    left_limit = col_x_min + page_width * _NUMBER_LEFT_RATIO
    starts: list[int] = []
    last = 0
    for index, line in enumerate(lines):
        number = question_number(line.text)
        if number is None or number <= 0:
            continue
        if line.x1 > left_limit:
            continue
        if number <= last:
            continue
        if last and number - last > _MAX_NUMBER_GAP:
            continue
        starts.append(index)
        last = number
    if len(starts) < 2:
        return []
    boundaries = [0] + starts[1:]
    segments: list[list[TextLine]] = []
    for position, begin in enumerate(boundaries):
        end = boundaries[position + 1] if position + 1 < len(boundaries) else len(lines)
        segments.append(lines[begin:end])
    return segments


def group_into_questions(lines: list[TextLine], page_width: float) -> list[dict]:
    """把文本行聚合为题目块。

    合并了三个来源的逻辑：
    1) 修复跨栏题号回退 / 紧间距粘题 / 双栏连续性（AI 修复）
    2) 页眉 preamble + 作答 answer 字段（队友新增）
    3) 页码标题关键字过滤（AI 修复）

    最终产物：每个 question dict 含 qid / column / bbox / text / confidence
    （可选 answer、preamble）。
    """
    if not lines:
        return []

    questions: list[dict] = []
    preamble: list[TextLine] = []  # 首个题号出现前的行 → 写入 questions[0]["preamble"]
    last_number = 0  # 跨栏全局共享
    seen_any_question = False  # 是否已见过含题号的 cluster

    columns = detect_columns(lines, page_width)
    for col_idx, (x_min, x_max) in enumerate(columns):
        is_last_col = col_idx == len(columns) - 1
        column_lines = sorted(
            [
                l
                for l in lines
                if (x_min <= l.center_x <= x_max if is_last_col else x_min <= l.center_x < x_max)
            ],
            key=lambda l: (l.y1, l.x1),
        )
        if not column_lines:
            continue

        coarse_clusters = _cluster_by_gap(column_lines)
        col_width = max(1.0, float(x_max) - float(x_min))
        numbered = _numbered_segments(column_lines, col_width, col_x_min=float(x_min))
        if len(numbered) >= 2:
            coarse_clusters = numbered
        for cluster in coarse_clusters:
            # 页边手写的 A/B/C/D 常常排在本簇第一行，不能只看 cluster[0]
            numbered_index = next(
                (i for i, line in enumerate(cluster) if question_number(line.text) is not None),
                None,
            )
            cluster_top_q = (
                question_number(cluster[numbered_index].text)
                if numbered_index is not None
                else None
            )

            # 页码标题关键字过滤：跳过学年/学期/检测等纯标题行
            if cluster_top_q is None and any(kw in cluster[0].text for kw in _HEADER_TITLE_KEYWORDS):
                continue

            # 首次题号前的无题号 cluster（姓名学号/说明）→ 归入 preamble
            if not seen_any_question:
                if cluster_top_q is None:
                    preamble.extend(cluster)
                    continue
                else:
                    if numbered_index:
                        preamble.extend(cluster[:numbered_index])
                        cluster = cluster[numbered_index:]
                    seen_any_question = True

            # coarse cluster 判据：
            #   从无题号跳到有题号（密封线 → 真实题目）→ jumped_to_question=True → >= 也算新题
            #   同题内步骤号或题号递增 → 只有 > 才算新题
            # 题号跳号（如 1,2,5）时允许 >=，否则必须严格递增；
            # 旧实现会重新聚类再用 .index(cluster) 反查，真卷上会抛 ValueError is not in list
            jumped_to_question = (
                cluster_top_q is not None and cluster_top_q > last_number + 1
            )
            sub_clusters = _split_cluster_by_question(cluster)
            for sub in sub_clusters:
                number = question_number(sub[0].text)
                candidate_qid = f"Q{number}" if number is not None else ""
                already_seen = any(q.get("qid") == candidate_qid for q in questions) if candidate_qid else False
                if number is None or already_seen:
                    is_new = False
                else:
                    is_new = number > last_number

                if is_new:
                    last_number = number
                    questions.append(
                        {
                            "qid": candidate_qid,
                            "column": col_idx,
                            "bbox": _bbox(sub),
                            "text": "\n".join(l.text for l in sub),
                            "answer": "",
                            "confidence": round(sum(l.confidence for l in sub) / len(sub), 3),
                        }
                    )
                    kept = _split_answer(questions[-1], sub)
                    if kept:
                        questions[-1]["text"] = kept
                elif questions:
                    target = questions[-1]
                    prev_left = target["bbox"][0]
                    target["bbox"] = _merge_bbox(target["bbox"], _bbox(sub))
                    kept = _split_answer(target, sub, allow_first=True, stem_left_override=prev_left)
                    if kept:
                        target["text"] = target["text"] + "\n" + kept
                else:
                    placeholder = len(questions) + 1
                    last_number = max(last_number, number if number is not None else 0)
                    questions.append(
                        {
                            "qid": f"Q{placeholder}",
                            "column": col_idx,
                            "bbox": _bbox(sub),
                            "text": "\n".join(l.text for l in sub),
                            "answer": "",
                            "confidence": round(sum(l.confidence for l in sub) / len(sub), 3),
                        }
                    )
                    _merge_review_meta(questions[-1], sub, [])

    if questions and preamble:
        questions[0]["preamble"] = "\n".join(l.text for l in preamble)
    return questions


def analyze_page(lines: list[TextLine], page_width: float) -> dict:
    """页面级分析：返回版式类型与题目块。"""
    layout = detect_layout(lines, page_width)
    questions = group_into_questions(lines, page_width)
    return {"layout": layout, "questions": questions}
