"""提示词分层（Triage）单测。"""
from __future__ import annotations

import pytest

from app.llm.triage import TIER_SPECS, classify, tier_payload


@pytest.mark.parametrize(
    ("question", "code"),
    [
        ("什么是摩尔纹", "T0"),
        ("RAM 的全称是什么", "T0"),
        ("为什么会有摩尔纹", "T1"),
        ("数字电路和模拟电路的区别", "T1"),
        ("怎么求二阶行列式的值", "T2"),
        ("用戴维南定理算这个电路的等效电阻", "T2"),
        ("证明该函数连续，并分别求左右极限", "T3"),
        ("如果让你设计一个低功耗方案，你会怎么权衡", "T4"),
    ],
)
def test_classify_tiers(question: str, code: str) -> None:
    assert classify(question).code == code


def test_every_tier_has_budget_and_rule() -> None:
    assert set(TIER_SPECS) == {"T0", "T1", "T2", "T3", "T4"}
    for spec in TIER_SPECS.values():
        assert spec.reply_limit > 0
        assert spec.max_tokens > 0
        assert spec.rule
    limits = [TIER_SPECS[c].reply_limit for c in ("T0", "T1", "T2", "T3", "T4")]
    assert limits == sorted(limits), "层级越高，回复预算应单调不减"


def test_payload_shape() -> None:
    payload = tier_payload(classify("证明并分别求极限"))
    assert payload["code"] == "T3"
    assert payload["label"] == "综合推导"
    assert payload["depth"] >= 1


def test_empty_question_defaults_to_t2() -> None:
    assert classify("").code == "T2"
