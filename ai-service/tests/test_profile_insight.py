import json
import time

import httpx
from fastapi.testclient import TestClient

from app.api import internal
from app.api.main import app
from app.core.security import sign
from app.llm.client import LlmClient


def signed_headers(body: bytes, trace: str = "tr-profile") -> dict:
    timestamp = str(int(time.time()))
    return {
        "Content-Type": "application/json",
        "X-Timestamp": timestamp,
        "X-Sign": sign(timestamp, body),
        "X-Trace-Id": trace,
    }


def profile_payload() -> bytes:
    return json.dumps(
        {
            "subject": "cs_408",
            "dimensions": [
                {"name": "概念精准度", "score": 62, "basis": "掌握度与概念错题占比"},
                {"name": "运算稳定性", "score": 48, "basis": "计算失误与步骤遗漏"},
                {"name": "知识迁移力", "score": 71, "basis": "跨次斜率与变式表现"},
                {"name": "前置基础牢固度", "score": 55, "basis": "先修节点掌握均分"},
                {"name": "记忆保持力", "score": 66, "basis": "FSRS 稳定性与复习完成率"},
            ],
            "archetype": {
                "code": "concept_refiner",
                "title": "概念辨析攻坚型",
                "tagline": "运算稳健但定义边界易混",
                "advice": "用苏格拉底逐阶自问前提边界",
            },
            "errorDna": [
                {"type": "概念混淆", "count": 3, "ratio": 60.0},
                {"type": "计算失误", "count": 2, "ratio": 40.0},
            ],
            "leverageTargets": [
                {
                    "kpCode": "CS408-OS-011",
                    "kpName": "虚拟内存",
                    "mastery": 0.45,
                    "downstreamCount": 2,
                    "leverageScore": 70.2,
                }
            ],
        },
        ensure_ascii=False,
    ).encode("utf-8")


def test_profile_insight_rejects_invalid_hmac():
    client = TestClient(app)
    body = profile_payload()
    headers = signed_headers(body)
    headers["X-Sign"] = "bad-signature"

    response = client.post("/internal/profile-insight", content=body, headers=headers)

    assert response.status_code == 401


def test_profile_insight_requires_dimensions(monkeypatch):
    monkeypatch.setattr(internal, "_profile_llm", lambda: LlmClient(mock=True))
    client = TestClient(app)
    body = json.dumps({"subject": "cs_408", "dimensions": []}, ensure_ascii=False).encode("utf-8")

    response = client.post("/internal/profile-insight", content=body, headers=signed_headers(body))

    assert response.status_code == 400


def test_profile_insight_offline_returns_three_evidence_insights(monkeypatch):
    monkeypatch.setattr(internal, "_profile_llm", lambda: LlmClient(mock=True))
    client = TestClient(app)
    body = profile_payload()

    response = client.post("/internal/profile-insight", content=body, headers=signed_headers(body))

    assert response.status_code == 200
    data = response.json()
    assert data["model"] == "deterministic_rule"
    assert data["subject"] == "cs_408"
    assert len(data["insights"]) == 3
    assert all(item["title"] and item["detail"] and item["evidence"] for item in data["insights"])
    assert "运算稳定性" in data["insights"][0]["detail"]
    assert "虚拟内存" in data["insights"][2]["detail"]
    assert data["motto"]
    assert data["reviewRhythm"]


def test_profile_insight_uses_llm_with_mock_transport(monkeypatch):
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["url"] = str(request.url)
        captured["payload"] = json.loads(request.content)
        content = {
            "insights": [
                {"title": "概念补强", "detail": "概念精准度仅 62/100，定义边界是首要漏点。", "evidence": "概念精准度 62/100"},
                {"title": "运算稳态", "detail": "运算稳定性 48/100，计算失误占错因 40%。", "evidence": "计算失误 2 次 / 40%"},
                {"title": "杠杆突破", "detail": "虚拟内存掌握度 45%，可解锁 2 个下游考点。", "evidence": "虚拟内存 45% / 下游 2 个"},
            ],
            "motto": "先补概念边界，再刷变式巩固。",
            "reviewRhythm": "每日 20 分钟：10 分钟 FSRS + 10 分钟变式。",
        }
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(content, ensure_ascii=False)}}]})

    llm = LlmClient(
        base_url="https://llm.example/v1",
        api_key="test-key",
        model="qwen-plus",
        transport=httpx.MockTransport(handler),
    )
    monkeypatch.setattr(internal, "_profile_llm", lambda: llm)
    client = TestClient(app)
    body = profile_payload()

    response = client.post("/internal/profile-insight", content=body, headers=signed_headers(body))

    assert response.status_code == 200
    data = response.json()
    assert data["model"] == "qwen-plus"
    assert len(data["insights"]) == 3
    assert data["insights"][0]["title"] == "概念补强"
    assert data["motto"] == "先补概念边界，再刷变式巩固。"
    assert captured["url"].endswith("/chat/completions")
    prompt = captured["payload"]["messages"][0]["content"]
    assert "dimensions" in prompt
    assert "概念精准度" in prompt
    assert "虚拟内存" in prompt


def test_profile_insight_falls_back_on_malformed_llm(monkeypatch):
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
    body = profile_payload()

    response = client.post("/internal/profile-insight", content=body, headers=signed_headers(body))

    assert response.status_code == 200
    data = response.json()
    assert data["model"] == "deterministic_rule"
    assert len(data["insights"]) == 3
