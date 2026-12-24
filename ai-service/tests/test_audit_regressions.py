import json
from types import SimpleNamespace

import numpy as np

from app.core.task_state import write_task_status
from app.llm.client import _parse_llm_json
from app.llm.guard import analyze_with_guard
from app.llm.variant_grader import grade_variant
from app.pipelines.ocr_adapter import HttpAdapter, OcrBlock, OcrResult
from app.pipelines.structure import TextLine, group_into_questions
from app.rag.embedder import HashingEmbedder
from app.rag.retriever import RetrievedChunk


class _FakePipe:
    def __init__(self, store: dict[str, str]):
        self._store = store
        self._ops: list[tuple] = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def watch(self, key):
        pass

    def get(self, key):
        return self._store.get(key)

    def multi(self):
        self._ops.clear()

    def set(self, key, value, ex=None):
        self._ops.append((key, value))

    def execute(self):
        for key, value in self._ops:
            self._store[key] = value


class _FakeRedis:
    def __init__(self, store: dict[str, str]):
        self._store = store

    def pipeline(self):
        return _FakePipe(self._store)


def test_guard_refusal_clears_unvalidated_payload():
    class _FakeLlm:
        def analyze(self, stem, retrievals, errors=None, subject=None):
            return {
                "error_type": "概念混淆",
                "analysis": [{"claim_id": "c1", "text": "凭空编造的结论"}],
                "citations": [{"claim_id": "c1", "chunk_codes": ["FAKE-9999"]}],
                "variants": [{"stem": "unvalidated", "answer": "x"}],
            }

    embedder = HashingEmbedder()
    retrievals = [RetrievedChunk("KP-1", "MATH-0001", "函数单调性定义", 0.92)]
    outcome = analyze_with_guard(_FakeLlm(), embedder, "求函数单调区间", retrievals, max_attempts=2)
    assert outcome.is_refused is True
    assert outcome.payload is None


def test_task_state_blocks_update_after_terminal():
    store = {"task:T1:status": json.dumps({"taskNo": "T1", "retryCount": 0, "status": "SUCCEEDED"})}
    client = _FakeRedis(store)
    ok = write_task_status(client, "T1", 0, {"status": "GENERATING", "progress": 60}, mode="update")
    assert ok is False
    assert json.loads(store["task:T1:status"])["status"] == "SUCCEEDED"


def test_parse_llm_json_handles_mixed_latex_and_underline():
    raw = r'{"stem": "已知 \\Delta > 0 且 \underline{AB}=2，求 \frac{1}{2} + \theta"}'
    parsed = _parse_llm_json(raw)
    assert "\\Delta" in parsed["stem"]
    assert "\\frac{1}{2}" in parsed["stem"]
    assert "\\theta" in parsed["stem"]


def test_variant_grader_rejects_nan_score():
    class _NanTransport:
        pass

    class _MockLlm:
        model = "qwen-plus"
        api_key = "k"
        base_url = "https://example.invalid/v1"
        timeout = 5

        def __init__(self):
            import httpx

            self._transport = httpx.MockTransport(
                lambda req: httpx.Response(
                    200,
                    json={"choices": [{"message": {"content": '{"score": "NaN", "verdict": "correct"}'}}]},
                )
            )

    res = grade_variant(
        _MockLlm(),
        stem="1+1=?",
        reference_answer="2",
        reference_explanation="1+1=2",
        user_answer="999",
        kp_name="加法",
    )
    assert res["score"] < 100
    assert res["model"] == "deterministic_rule"


def test_double_column_right_side_segmentation():
    lines = [
        TextLine("1. 左栏第一题", 40, 100, 380, 130, 0.95),
        TextLine("解：第一题步骤", 45, 135, 380, 165, 0.95),
        TextLine("2. 左栏第二题", 40, 260, 380, 290, 0.95),
        TextLine("3. 右栏第三题", 540, 100, 900, 130, 0.95),
        TextLine("解：第三题步骤", 545, 135, 900, 165, 0.95),
        TextLine("4. 右栏第四题", 540, 175, 900, 205, 0.95),
    ]
    qs = group_into_questions(lines, page_width=1000.0)
    assert [q["qid"] for q in qs] == ["Q1", "Q2", "Q3", "Q4"]


def test_http_adapter_falls_back_on_baidu_error_code():
    class _Fallback:
        name = "rapidocr"

        def parse(self, image_path):
            return OcrResult(provider="rapidocr", blocks=[OcrBlock("fallback ok", (0, 0, 10, 10), 0.9)])

    def bad_req(_path):
        raise RuntimeError("baidu ocr error 110: Access token invalid")

    adapter = HttpAdapter("baidu_paper", bad_req, fallback=_Fallback())
    res = adapter.parse("dummy.png")
    assert res.provider == "rapidocr"
    assert res.blocks[0].text == "fallback ok"
