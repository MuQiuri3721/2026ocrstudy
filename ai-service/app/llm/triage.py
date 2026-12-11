"""提示词分层（Triage）：先判断这道题要答到多深，再决定用哪套提示词与预算。

简单题（“什么是摩尔纹”）不该被判成需要五步推导而写成长篇；
综合题（“证明并分别求出”）也不该被压成一句结论。
分档只依赖题面文本特征，确定性、可单测、不额外产生一次大模型调用。
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True)
class TierSpec:
    code: str
    label: str
    depth: int
    reply_limit: int
    max_tokens: int
    steps: int
    rule: str


TIER_SPECS: Final[dict[str, TierSpec]] = {
    "T0": TierSpec(
        code="T0", label="事实查询", depth=1, reply_limit=160, max_tokens=360, steps=0,
        rule="只给一句话结论 + 1 条依据或公式，不要展开解题步骤，不要给变式。",
    ),
    "T1": TierSpec(
        code="T1", label="概念理解", depth=2, reply_limit=240, max_tokens=520, steps=1,
        rule="先给定义或核心判断，再用 1–2 句说明它解决什么问题，可举一个最小例子。",
    ),
    "T2": TierSpec(
        code="T2", label="方法应用", depth=3, reply_limit=320, max_tokens=700, steps=3,
        rule="先给方法与适用条件，再分 2–3 步演示怎么用，最后提示一个常见错误。",
    ),
    "T3": TierSpec(
        code="T3", label="综合推导", depth=4, reply_limit=480, max_tokens=1100, steps=5,
        rule="按小问逐条拆解，每步写清依据（公式/定理）与代入过程，最多 5 步，最后汇总答案。",
    ),
    "T4": TierSpec(
        code="T4", label="开放探究", depth=4, reply_limit=520, max_tokens=1200, steps=4,
        rule="先界定问题与约束，再给 2–3 条可行路径及各自代价，最后给判断标准，不要只给一个答案。",
    ),
}

_OPEN = re.compile(r"设计|评价|评估|方案|优化|改进|如果|假如|若是|谈谈|比较.{0,4}优劣|你会怎么")
_PROOF = re.compile(r"证明|推导|求解|计算|分别|并求|并说明|第\s*[一二三四1-4]\s*问|多问")
_FACT = re.compile(r"是什么|什么是|叫什么|定义|含义|哪个|多少|何时|什么时候|谁|全称|缩写|等于多少")
_CONCEPT = re.compile(r"为什么|原因|区别|异同|差异|关系|作用|意义|怎么理解|如何理解")
_APPLY = re.compile(r"怎么求|如何求|怎么算|如何算|怎么解|怎么用|举例|步骤|方法")

_CLAUSE_SPLIT = re.compile(r"[；;。]|(?<=\?)\s*")


def _clause_count(text: str) -> int:
    return len([seg for seg in _CLAUSE_SPLIT.split(text) if seg.strip()])


def classify(question: str) -> TierSpec:
    """把题面分成 T0–T4；判定顺序是 开放 > 证明/多问 > 事实 > 概念 > 应用 > 默认。"""
    text = (question or "").strip()
    if not text:
        return TIER_SPECS["T2"]

    if _OPEN.search(text):
        return TIER_SPECS["T4"]

    if _PROOF.search(text) or (_clause_count(text) >= 2 and len(text) >= 40):
        return TIER_SPECS["T3"]

    if _FACT.search(text) and len(text) <= 30:
        return TIER_SPECS["T0"]

    if _CONCEPT.search(text):
        return TIER_SPECS["T1"]

    if _APPLY.search(text) or "求" in text or "算" in text:
        return TIER_SPECS["T2"]

    return TIER_SPECS["T2"]


def tier_payload(spec: TierSpec) -> dict[str, object]:
    return {
        "code": spec.code,
        "label": spec.label,
        "depth": spec.depth,
        "steps": spec.steps,
    }
