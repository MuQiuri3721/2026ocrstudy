"""手写笔记识别护栏与切块的单元测试（不访问外部模型）。"""
import asyncio

import numpy as np

from app.pipelines import note_vision
from app.pipelines.note_vision import (
    _merge,
    _option_warnings,
    _split_page,
    instability_reason,
    recognize_note,
)


def test_split_page_creates_overlapping_segments():
    page = np.zeros((2000, 800, 3), dtype=np.uint8)
    segments = _split_page(page, 2)
    assert len(segments) == 2
    assert all(seg.shape[1] == 800 for seg in segments)
    # 重叠：第二段顶部应回到第一段底部之前
    assert segments[0].shape[0] + segments[1].shape[0] > 2000


def test_split_page_short_image_not_split():
    page = np.zeros((300, 800, 3), dtype=np.uint8)
    assert len(_split_page(page, 2)) == 1


def test_instability_reason_accepts_normal_text():
    text = "## 多元函数极值\n\n例：求 $z=x^2$ 的极值。\n\n1. 求驻点\n2. 判断 $AC-B^2$"
    assert instability_reason(text) == ""


def test_instability_reason_flags_quad_flood():
    text = "识别结果\n" + "\\quad " * 12
    assert "quad" in instability_reason(text)


def test_instability_reason_flags_repeated_lines():
    text = "\n".join(["$\\quad$ 填充"] * 12)
    assert instability_reason(text) != ""


def test_instability_reason_flags_illegal_command():
    text = "解：$y' + \\frac{1}{x}y = x + 3 + \\frac{2}{x}$ 然后 \\x 乱码填充内容"
    assert "\\x" in instability_reason(text)


def test_instability_reason_flags_too_short():
    assert instability_reason("ok") == "输出过短"


def test_option_warnings_detects_identical_options():
    markdown = "\n".join(
        [
            "3. 干涉条纹间距为（B）。",
            "A. $\\frac{\\lambda d'}{n d}$",
            "B. $\\frac{\\lambda d'}{n d}$",
            "C. $\\frac{\\lambda d'}{n d}$",
            "D. $\\frac{\\lambda d'}{n d}$",
        ]
    )
    assert _option_warnings(markdown)


def test_option_warnings_silent_for_distinct_options():
    markdown = "\n".join(
        [
            "1. 选择（A）。",
            "A. $\\frac{3\\lambda}{2n}$",
            "B. $\\frac{3\\lambda}{n}$",
            "C. $\\frac{3\\lambda}{2}$",
            "D. $3\\lambda$",
        ]
    )
    assert _option_warnings(markdown) == []


def test_merge_drops_overlapping_lines():
    first = "A\nB\nC"
    second = "B\nC\nD"
    assert _merge([first, second]) == "A\nB\nC\nD"


def test_recognize_note_missing_file():
    result = asyncio.run(recognize_note("not-exists.jpg"))
    assert result["markdown"] == ""
    assert result["stats"].get("error")


def test_recognize_note_without_api_key(monkeypatch):
    monkeypatch.setattr(note_vision.settings, "vlm_api_key", "")
    result = asyncio.run(recognize_note("any.png"))
    assert "未配置" in " ".join(result["warnings"]) or result["stats"].get("error")
