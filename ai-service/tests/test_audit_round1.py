import json
from pathlib import Path

from app.llm.chat import _normalize_messages
from app.llm.client import _parse_llm_json
from app.llm.guard import run_guard
from app.llm.variant_grader import _deterministic_grade
from app.pipelines.ocr_adapter import _parse_items
from app.pipelines.pdf_loader import parse_page_range
from app.pipelines.structure import TextLine, group_into_questions
from app.rag.embedder import HashingEmbedder
from app.rag.index_reader import Chunk
from app.rag.synonyms import expand_query


def test_parse_page_range_clamps_huge_span():
    assert parse_page_range("1-999999999", 3) == [1, 2, 3]
    assert parse_page_range("10-20", 3) == []


def test_baidu_doc_analysis_dict_words_parsed():
    payload = {
        "results": [
            {
                "words": {
                    "word": "1. 求极限",
                    "words_location": {"left": 10, "top": 20, "width": 100, "height": 24},
                }
            }
        ]
    }
    res = _parse_items(payload, "baidu_paper")
    assert len(res.blocks) == 1
    assert res.blocks[0].text == "1. 求极限"
    assert res.blocks[0].bbox == (10.0, 20.0, 110.0, 44.0)


def test_parse_llm_json_repairs_latex_control_chars_on_valid_json():
    raw = '{"formula": "$\\frac{1}{2} + \\tan\\theta + \\beta \\rightarrow 0$"}'
    parsed = _parse_llm_json(raw)
    assert parsed["formula"] == "$\\frac{1}{2} + \\tan\\theta + \\beta \\rightarrow 0$"


def test_run_guard_sanitizes_malformed_items():
    embedder = HashingEmbedder()
    from app.rag.index_reader import RetrievedChunk
    retrievals = [RetrievedChunk(chunk_code="CHK-1", kp_code="kp", content="函数单调性定义", score=0.9)]
    payload = {
        "analysis": [
            "bad-string",
            {"claim_id": None, "text": "函数单调性定义"},
        ],
        "citations": [
            "bad-cite",
            {"claim_id": "c1", "chunk_codes": "CHK-1"},
        ],
    }
    outcome = run_guard(payload, retrievals, embedder, support_threshold=0.1)
    assert outcome.passed
    assert outcome.payload is not None
    assert len(outcome.payload["analysis"]) == 1
    assert outcome.payload["analysis"][0]["claim_id"] == "c1"
    assert outcome.payload["citations"][0]["chunk_codes"] == ["CHK-1"]


def test_structure_splits_single_line_answer_and_avoids_duplicate_qids():
    lines = [
        TextLine("1. 求导", 50, 50, 220, 70, 0.95),
        TextLine("答：x=1", 60, 120, 180, 140, 0.9),
        TextLine("2. 求极值", 50, 200, 220, 220, 0.95),
        TextLine("2. 同号续行", 50, 260, 220, 280, 0.95),
    ]
    qs = group_into_questions(lines, 800)
    qids = [q["qid"] for q in qs]
    assert qids == ["Q1", "Q2"]
    assert "答：x=1" in qs[0]["answer"]
    assert "答：x=1" not in qs[0]["text"]


def test_deterministic_grade_does_not_pass_wrong_single_char_answer():
    res = _deterministic_grade("选择题", "A", "", "D", "集合")
    assert res["isCorrect"] is False
    assert res["score"] == 0


def test_chat_normalize_skips_non_dict_items():
    cleaned = _normalize_messages(["bad", {"role": "user", "content": "hello"}])
    assert cleaned == [{"role": "user", "content": "hello"}]


def test_synonyms_do_not_pollute_non_cs_subjects():
    assert "信号量" not in expand_query("PV=nRT 理想气体", subject="physics_high")
    assert "路由" not in expand_query("a road trip", subject="english_high")
    assert "进程同步" in expand_query("pv 操作同步", subject="cs_408")
