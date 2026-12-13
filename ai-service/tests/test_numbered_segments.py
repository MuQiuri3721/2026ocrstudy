"""题号序列切分：真实试卷里题号紧挨着上一题，靠行距切不开，必须靠题号。"""
from app.pipelines.structure import TextLine, _numbered_segments, group_into_questions


def _line(text: str, y1: float, x1: float = 40.0, height: float = 20.0) -> TextLine:
    return TextLine(text, x1, y1, x1 + 300, y1 + height, confidence=0.95)


def test_dense_numbered_lines_split_by_number() -> None:
    # 11 与 12 只差 20px，行距判据会失败；题号序列仍然要切开
    lines = [
        _line("11.因式分解：4a²-16a+16", 60),
        _line("12.端午节是我国传统佳节", 80),
        _line("13.如图，航拍无人机", 152),
        _line("14.如图，在Rt△ABC中", 414),
    ]
    segments = _numbered_segments(lines, page_width=800)
    assert len(segments) == 4
    assert [seg[0].text[:2] for seg in segments] == ["11", "12", "13", "14"]


def test_number_outside_left_margin_is_ignored() -> None:
    lines = [
        _line("11.第一题", 60),
        _line("12.第二题", 80),
        _line("3.2 由题意可知", 120, x1=300),  # 正文里的 3.2，不是题号
    ]
    segments = _numbered_segments(lines, page_width=800)
    assert len(segments) == 2


def test_single_number_falls_back() -> None:
    lines = [_line("1.只有一道题", 60), _line("解答略", 90)]
    assert _numbered_segments(lines, page_width=800) == []


def test_group_into_questions_uses_numbers() -> None:
    lines = [
        _line("11.因式分解", 60),
        _line("12.端午节", 80),
        _line("13.航拍无人机", 152),
    ]
    questions = group_into_questions(lines, page_width=800)
    assert [q["qid"] for q in questions] == ["Q11", "Q12", "Q13"]
