import json
import time

import httpx
from fastapi.testclient import TestClient

from app.api import internal
from app.api.main import app
from app.core.security import sign
from app.llm.client import LlmClient
from app.llm.variant_grader import grade_variant


def _payload(user_answer: str = "对称轴是 x=3，开口向上，所以单调递减区间是 (-∞,3)") -> bytes:
    return json.dumps(
        {
            "stem": "求 f(x)=x^2-6x+5 的单调递减区间。",
            "referenceAnswer": "对称轴 x=3，开口向上，单调递减区间为 (-∞,3)",
            "referenceExplanation": "二次函数开口向上，对称轴左侧递减。",
            "userAnswer": user_answer,
            "kpName": "二次函数单调性",
            "subject": "math_high",
        },
        ensure_ascii=False,
    ).encode("utf-8")


def signed_headers(body: bytes, trace: str = "tr-grade") -> dict:
    timestamp = str(int(time.time()))
    return {
        "Content-Type": "application/json",
        "X-Timestamp": timestamp,
        "X-Sign": sign(timestamp, body),
        "X-Trace-Id": trace,
    }


def test_offline_grade_full_match_is_correct():
    result = grade_variant(
        LlmClient(mock=True),
        stem="求 f(x)=x^2-6x+5 的单调递减区间。",
        reference_answer="对称轴 x=3，开口向上，单调递减区间为 (-∞,3)",
        reference_explanation="二次函数开口向上，对称轴左侧递减。",
        user_answer="对称轴是 x=3，开口向上，所以单调递减区间是 (-∞,3)",
        kp_name="二次函数单调性",
    )

    assert result["score"] >= 80
    assert result["verdict"] == "correct"
    assert result["isCorrect"] is True
    assert result["model"] == "deterministic_rule"


def test_offline_grade_partial_and_wrong():
    partial = grade_variant(
        LlmClient(mock=True),
        stem="求 f(x)=x^2-6x+5 的单调递减区间。",
        reference_answer="对称轴 x=3，开口向上，单调递减区间为 (-∞,3)",
        reference_explanation="二次函数开口向上，对称轴左侧递减。",
        user_answer="对称轴是 x=3",
        kp_name="二次函数单调性",
    )
    assert 45 <= partial["score"] < 80
    assert partial["verdict"] == "partial"
    assert partial["errorStep"]

    wrong = grade_variant(
        LlmClient(mock=True),
        stem="求 f(x)=x^2-6x+5 的单调递减区间。",
        reference_answer="对称轴 x=3，开口向上，单调递减区间为 (-∞,3)",
        reference_explanation="二次函数开口向上，对称轴左侧递减。",
        user_answer="今天天气很好",
        kp_name="二次函数单调性",
    )
    assert wrong["score"] < 45
    assert wrong["verdict"] == "wrong"

    empty = grade_variant(
        LlmClient(mock=True),
        stem="求单调区间",
        reference_answer="(-∞,3)",
        user_answer="",
        kp_name="单调性",
    )
    assert empty["score"] == 0
    assert empty["verdict"] == "wrong"


def test_grade_with_mock_transport():
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["payload"] = json.loads(request.content)
        content = {
            "score": 88,
            "verdict": "correct",
            "errorStep": "",
            "feedback": "对称轴与开口方向判断正确，区间结论正确。",
            "improvementTip": "补充一步回代验证端点取舍。",
        }
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(content, ensure_ascii=False)}}]})

    llm = LlmClient(
        base_url="https://llm.example/v1",
        api_key="test-key",
        model="qwen-plus",
        transport=httpx.MockTransport(handler),
    )

    result = grade_variant(
        llm,
        stem="求 f(x)=x^2-6x+5 的单调递减区间。",
        reference_answer="对称轴 x=3，开口向上，单调递减区间为 (-∞,3)",
        reference_explanation="二次函数开口向上，对称轴左侧递减。",
        user_answer="对称轴是 x=3，开口向上，所以单调递减区间是 (-∞,3)",
        kp_name="二次函数单调性",
        subject="math_high",
    )

    assert result["score"] == 88
    assert result["verdict"] == "correct"
    assert result["model"] == "qwen-plus"
    assert result["feedback"].startswith("对称轴")
    prompt = captured["payload"]["messages"][0]["content"]
    assert "学生作答" in prompt
    assert "对称轴是 x=3" in prompt


def test_internal_grade_variant_hmac_and_validation(monkeypatch):
    monkeypatch.setattr(internal, "_profile_llm", lambda: LlmClient(mock=True))
    client = TestClient(app)
    body = _payload()

    bad = signed_headers(body)
    bad["X-Sign"] = "bad"
    assert client.post("/internal/grade-variant", content=body, headers=bad).status_code == 401

    ok = client.post("/internal/grade-variant", content=body, headers=signed_headers(body))
    assert ok.status_code == 200
    assert ok.json()["verdict"] == "correct"

    missing = json.dumps({"stem": "题目"}, ensure_ascii=False).encode("utf-8")
    response = client.post("/internal/grade-variant", content=missing, headers=signed_headers(missing))
    assert response.status_code == 400
