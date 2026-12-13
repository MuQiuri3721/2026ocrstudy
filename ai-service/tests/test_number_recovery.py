"""小字号题号找回（number_recovery）的单元测试。

覆盖队友新增的左侧窄条放大 → 二次 OCR → 锚点挂载链路：
- 图像尺寸守卫与识别异常兜底
- 小数/越界/非法题号过滤与近重复锚点去重
- 锚点按 y 坐标挂到左侧无题号文本行，且不重复占用同一行
"""
import numpy as np
import pytest

from app.pipelines.number_recovery import attach_numbers, recover_anchors
from app.pipelines.ocr_adapter import OcrBlock, OcrResult
from app.pipelines.structure import TextLine


def block(text: str, y: float, x: float = 10.0, width: float = 120.0) -> OcrBlock:
    return OcrBlock(text=text, bbox=[x, y, x + width, y + 20], confidence=0.9)


def line(text: str, y1: float, x1: float = 10.0, height: float = 20.0) -> TextLine:
    return TextLine(text=text, x1=x1, y1=y1, x2=x1 + 300, y2=y1 + height, confidence=0.9)


class FakeAdapter:
    def __init__(self, blocks=None, raise_error=False):
        self.blocks = blocks or []
        self.raise_error = raise_error
        self.calls = []

    def parse_image(self, image, page_no=1):
        self.calls.append((image.shape, page_no))
        if self.raise_error:
            raise RuntimeError("ocr boom")
        return OcrResult(provider="fake", blocks=list(self.blocks))


class TestRecoverAnchors:
    def test_returns_empty_for_too_narrow_strip(self):
        image = np.zeros((600, 200, 3), dtype=np.uint8)  # 200*0.16=32 < 40
        adapter = FakeAdapter([block("5.题", 100)])
        assert recover_anchors(image, adapter, page_width=200) == []
        assert adapter.calls == []

    def test_returns_empty_for_too_short_image(self):
        image = np.zeros((150, 800, 3), dtype=np.uint8)
        adapter = FakeAdapter([block("5.题", 100)])
        assert recover_anchors(image, adapter, page_width=800) == []

    def test_returns_empty_when_ocr_raises(self):
        image = np.zeros((600, 800, 3), dtype=np.uint8)
        adapter = FakeAdapter(raise_error=True)
        assert recover_anchors(image, adapter, page_width=800) == []

    def test_collects_anchors_scaled_back_to_original(self):
        image = np.zeros((600, 800, 3), dtype=np.uint8)
        adapter = FakeAdapter([
            block("5.已知函数", 400),   # 放大 2 倍后的坐标 → 原图 y=200
            block("7．求圆心", 620),    # 全角点也认
        ])
        anchors = recover_anchors(image, adapter, page_width=800)
        assert anchors == [(200.0, 5), (310.0, 7)]

    def test_filters_decimals_illegal_and_out_of_range(self):
        image = np.zeros((600, 800, 3), dtype=np.uint8)
        adapter = FakeAdapter([
            block("3.2 由题意可知", 100),  # 小数守卫
            block("0.无效", 200),          # 题号 0
            block("41.超过上限", 300),      # > 40
            block("没有题号", 400),         # 无数字前缀
            block("9.有效", 500),
        ])
        assert recover_anchors(image, adapter, page_width=800) == [(250.0, 9)]

    def test_dedupes_nearby_same_number(self):
        image = np.zeros((600, 800, 3), dtype=np.uint8)
        adapter = FakeAdapter([
            block("6.题一", 400),
            block("6.题一重复", 402),  # |y 差| < 8 且题号相同 → 去重
        ])
        assert recover_anchors(image, adapter, page_width=800) == [(200.0, 6)]


class TestAttachNumbers:
    def test_returns_input_when_no_anchors(self):
        lines = [line("已知函数", 100)]
        patched, applied = attach_numbers(lines, [], page_width=800)
        assert patched == lines
        assert applied == 0

    def test_returns_input_when_no_lines(self):
        patched, applied = attach_numbers([], [(100.0, 5)], page_width=800)
        assert patched == []
        assert applied == 0

    def test_attaches_number_to_left_line_without_prefix(self):
        lines = [line("已知函数f(x)=x^2", 98, x1=10.0)]
        patched, applied = attach_numbers(lines, [(100.0, 5)], page_width=800)
        assert applied == 1
        assert patched[0].text == "5.已知函数f(x)=x^2"
        assert patched[0].y1 == 98  # 其余字段不变

    def test_skips_lines_outside_left_limit(self):
        lines = [line("右栏文字", 98, x1=700.0)]  # > 800*0.20
        patched, applied = attach_numbers(lines, [(100.0, 5)], page_width=800)
        assert applied == 0
        assert patched[0].text == "右栏文字"

    def test_skips_lines_already_having_question_number(self):
        lines = [line("3.已有题号", 98, x1=10.0)]
        patched, applied = attach_numbers(lines, [(100.0, 5)], page_width=800)
        assert applied == 0
        assert patched[0].text == "3.已有题号"

    def test_skips_line_far_above_anchor(self):
        lines = [line("太靠上", 10, x1=10.0)]  # y1+height=30 < 100-4
        patched, applied = attach_numbers(lines, [(100.0, 5)], page_width=800)
        assert applied == 0

    def test_breaks_when_past_anchor_window(self):
        lines = [line("太靠下", 300, x1=10.0)]  # y1=300 > 100+1.6*20
        patched, applied = attach_numbers(lines, [(100.0, 5)], page_width=800)
        assert applied == 0

    def test_each_line_taken_at_most_once(self):
        lines = [line("题目甲", 98, x1=10.0)]
        patched, applied = attach_numbers(lines, [(100.0, 5), (102.0, 6)], page_width=800)
        assert applied == 1
        assert patched[0].text == "5.题目甲"
