import json
import time

import httpx
from fastapi.testclient import TestClient

from app.api import internal
from app.api.main import app
from app.core.security import sign
from app.llm.client import LlmClient


def signed_headers(body: bytes, trace: str = "tr-growth") -> dict:
    timestamp = str(int(time.time()))
    return {
        "Content-Type": "application/json",
        "X-Timestamp": timestamp,
        "X-Sign": sign(timestamp, body),
        "X-Trace-Id": trace,
    }


def growth_payload() -> bytes:
    return json.dumps(
        {
            "subject": "math_high",
            "exams": [
                {"title": "T-OLD-1", "accuracyRate": 0.0, "avgMastery": 0.5},
                {"title": "T-OLD-2", "accuracyRate": 25.0, "avgMastery": 0.505},
                {"title": "T-OLD-3", "accuracyRate": 50.0, "avgMastery": 0.79},
            ],
            "conqueredKps": [
                {
                    "kpCode": "HS-M-FUNC-001",
                    "kpName": "函数的概念与表示",
                    "firstMastery": 0.4,
                    "latestMastery": 0.78,
                    "gain": 0.38,
                }
            ],
            "recurringWeakKps": [
                {
                    "kpCode": "HS-M-PROB-001",
                    "kpName": "概率与统计",
                    "appearances": 2,
                    "latestMastery": 0.45,
                }
            ],
            "summary": {
                "accuracyDelta": 50.0,
                "avgMasteryDelta": 0.29,
                "conqueredCount": 1,
                "recurringWeakCount": 1,
                "growthVelocity": 0.145,
                "bestExamTitle": "T-OLD-3",
            },
        },
        ensure_ascii=False,
    ).encode("utf-8")


def test_growth_report_rejects_invalid_hmac():
    client = TestClient(app)
    body = growth_payload()
    headers = signed_headers(body)
    headers["X-Sign"] = "bad-signature"

    response = client.post("/internal/growth-report", content=body, headers=headers)

    assert response.status_code == 401


def test_growth_report_requires_exams():
    client = TestClient(app)
    body = json.dumps({"subject": "math_high"}, ensure_ascii=False).encode("utf-8")

    response = client.post("/internal/growth-report", content=body, headers=signed_headers(body))

    assert response.status_code == 400


def test_growth_report_offline_uses_real_statistics(monkeypatch):
    monkeypatch.setattr(internal, "_profile_llm", lambda: LlmClient(mock=True))
    client = TestClient(app)
    body = growth_payload()

    response = client.post("/internal/growth-report", content=body, headers=signed_headers(body))

    assert response.status_code == 200
    data = response.json()
    assert data["model"] == "deterministic_rule"
    assert "3 份试卷" in data["headline"]
    assert "0.0%" in data["headline"] and "50.0%" in data["headline"]
    assert "函数的概念与表示" in data["conqueredHighlights"][0]
    assert "78%" in data["conqueredHighlights"][0]
    assert "概率与统计" in data["persistentRisks"][0]
    assert "2 次" in data["persistentRisks"][0]
    assert len(data["examDayChecklist"]) == 4
    assert "分" in data["predictedGainRange"]


def test_growth_report_offline_without_history_gives_baseline(monkeypatch):
    monkeypatch.setattr(internal, "_profile_llm", lambda: LlmClient(mock=True))
    client = TestClient(app)
    body = json.dumps(
        {
            "subject": "math_high",
            "exams": [],
            "conqueredKps": [],
            "recurringWeakKps": [],
            "summary": {"accuracyDelta": 0.0, "avgMasteryDelta": 0.0},
        },
        ensure_ascii=False,
    ).encode("utf-8")

    response = client.post("/internal/growth-report", content=body, headers=signed_headers(body))

    assert response.status_code == 200
    data = response.json()
    assert data["model"] == "deterministic_rule"
    assert "建立成长基线" in data["headline"]
    assert data["conqueredHighlights"]
    assert data["persistentRisks"]
    assert data["examDayChecklist"]
    assert data["predictedGainRange"]


def test_growth_report_uses_llm_with_mock_transport(monkeypatch):
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["payload"] = json.loads(request.content)
        content = {
            "headline": "3 份试卷正确率 0.0% → 50.0%，函数已攻克",
            "conqueredHighlights": ["函数掌握度 40% → 78%"],
            "persistentRisks": ["概率累计错 2 次"],
            "examDayChecklist": ["先做 3 道概率变式", "开考先写三查清单", "交卷前回看函数边界"],
            "predictedGainRange": "5–8 分",
        }
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": json.dumps(content, ensure_ascii=False)}}]},
        )

    llm = LlmClient(
        base_url="https://llm.example/v1",
        api_key="test-key",
        model="qwen-plus",
        transport=httpx.MockTransport(handler),
    )
    monkeypatch.setattr(internal, "_profile_llm", lambda: llm)
    client = TestClient(app)
    body = growth_payload()

    response = client.post("/internal/growth-report", content=body, headers=signed_headers(body))

    assert response.status_code == 200
    data = response.json()
    assert data["model"] == "qwen-plus"
    assert data["headline"].startswith("3 份试卷")
    assert data["conqueredHighlights"] == ["函数掌握度 40% → 78%"]
    assert data["persistentRisks"] == ["概率累计错 2 次"]
    assert len(data["examDayChecklist"]) == 3
    assert captured["url"].endswith("/chat/completions")
    prompt = captured["payload"]["messages"][0]["content"]
    assert "conqueredKps" in prompt
    assert "recurringWeakKps" in prompt
    assert "accuracyDelta" in prompt


def test_growth_report_falls_back_on_malformed_llm(monkeypatch):
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"choices": [{"message": {"content": "not-json"}}]})

    llm = LlmClient(
        base_url="https://llm.example/v1",
        api_key="test-key",
        model="qwen-plus",
        transport=httpx.MockTransport(handler),
    )
    monkeypatch.setattr(internal, "_profile_llm", lambda: llm)
    client = TestClient(app)
    body = growth_payload()

    response = client.post("/internal/growth-report", content=body, headers=signed_headers(body))

    assert response.status_code == 200
    data = response.json()
    assert data["model"] == "deterministic_rule"
    assert "3 份试卷" in data["headline"]
