import asyncio
from pathlib import Path

from app.core.config import Settings
from app.llm.growth_coach import _number
from app.llm.profile_insight import _safe_num
from app.llm.socratic import _deterministic_hint
from app.pipelines.mineru_adapter import MineruAdapter
from app.pipelines.ocr_adapter import _confidence_from_item
from app.pipelines.vlm_fallback import _run_coroutine, parse_question_parts


def test_config_redis_url_percent_encodes_special_chars():
    s = Settings(redis_password="p@ss:w/ord#?%")
    assert s.redis_url.startswith("redis://:p%40ss%3Aw%2Ford%23%3F%25@")


def test_confidence_from_item_handles_null_and_invalid():
    assert _confidence_from_item({"score": None}, default=0.8) == 0.8
    assert _confidence_from_item({"probability": {"average": None}}, default=0.7) == 0.7
    assert _confidence_from_item({"confidence": "bad"}, default=0.6) == 0.6


def test_nan_inf_guarded_in_growth_coach_and_profile_insight():
    assert _number("NaN", fallback=1.0) == 1.0
    assert _number("inf", fallback=2.0) == 2.0
    assert _safe_num(float("nan"), default=3.0) == 3.0
    assert _safe_num("Infinity", default=4.0) == 4.0


def test_parse_question_parts_preserves_valid_json_newlines_before_e():
    raw = '{"stem": "求值：\\ne=2.718", "answer": "$\\\\frac{1}{2}$"}'
    parts = parse_question_parts(raw)
    assert parts["stem"] == "求值：\ne=2.718"
    assert "\\frac{1}{2}" in parts["answer"]


def test_run_coroutine_preserves_inner_runtime_error():
    async def boom():
        raise RuntimeError("inner failure")

    try:
        _run_coroutine(boom())
        assert False, "expected RuntimeError"
    except RuntimeError as exc:
        assert "inner failure" in str(exc)


def test_mineru_available_requires_file(tmp_path: Path):
    adapter = MineruAdapter(exe=str(tmp_path))
    assert adapter.available() is False


def test_socratic_handles_non_string_prereqs():
    res = _deterministic_hint(
        level=1,
        title="概念定位",
        stem="求极限",
        student_answer="",
        error_type="概念混淆",
        kp_name="极限",
        user_thought="",
        chunks=[],
        prereqs=[123, "导数"],  # type: ignore[list-item]
    )
    assert "123 → 导数" in res["guide"]
