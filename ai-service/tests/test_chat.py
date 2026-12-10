import json
import time
from types import SimpleNamespace

import httpx
from fastapi.testclient import TestClient

from app.api import internal
from app.api.main import app
from app.core.security import sign
from app.llm.chat import generate_chat_reply
from app.llm.client import LlmClient
from app.rag.index_reader import RetrievedChunk


def signed_headers(body: bytes, trace: str = "tr-chat") -> dict:
    timestamp = str(int(time.time()))
    return {
        "Content-Type": "application/json",
        "X-Timestamp": timestamp,
        "X-Sign": sign(timestamp, body),
        "X-Trace-Id": trace,
    }


def chunk(code: str = "PHY-MAG-04-0001", content: str = "带电粒子垂直射入匀强磁场时做匀速圆周运动。") -> RetrievedChunk:
    return RetrievedChunk(chunk_code=code, kp_code="PHY-MAG-04", content=content, score=0.82)


def test_chat_rejects_invalid_hmac():
    client = TestClient(app)
    body = json.dumps({"mode": "direct", "messages": [{"role": "user", "content": "在吗"}]}).encode("utf-8")
    resp = client.post(
        "/internal/chat",
        content=body,
        headers={"Content-Type": "application/json", "X-Timestamp": "1", "X-Sign": "deadbeef"},
    )
    assert resp.status_code == 401


def test_chat_requires_messages(monkeypatch):
    monkeypatch.setattr(
        internal,
        "get_default_pipeline",
        lambda: SimpleNamespace(llm=LlmClient(mock=True), search=lambda *a, **k: []),
    )
    client = TestClient(app)
    body = json.dumps({"mode": "direct", "messages": []}).encode("utf-8")
    resp = client.post("/internal/chat", content=body, headers=signed_headers(body))
    assert resp.status_code == 400


def test_chat_direct_mock_mode(monkeypatch):
    monkeypatch.setattr(
        internal,
        "get_default_pipeline",
        lambda: SimpleNamespace(llm=LlmClient(mock=True), search=lambda *a, **k: [chunk()]),
    )
    client = TestClient(app)
    body = json.dumps(
        {"mode": "direct", "subject": "physics_high", "messages": [{"role": "user", "content": "圆周运动半径怎么求？"}]},
        ensure_ascii=False,
    ).encode("utf-8")
    resp = client.post("/internal/chat", content=body, headers=signed_headers(body))
    assert resp.status_code == 200
    data = resp.json()
    assert data["mode"] == "direct"
    assert "自查" in data["reply"]
    assert data["citations"] == ["PHY-MAG-04-0001"]
    assert data["grounded"] is True


def test_chat_socratic_mock_asks_question():
    result = generate_chat_reply(
        LlmClient(mock=True),
        mode="socratic",
        messages=[{"role": "user", "content": "洛伦兹力方向怎么判断"}],
        subject="physics_high",
        retrievals=[chunk()],
    )
    assert result["mode"] == "socratic"
    assert "？" in result["reply"]
    assert "PHY-MAG-04-0001" in result["citations"]


def test_chat_real_llm_filters_unknown_citations():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"choices": [{"message": {"content": "先判断条件 [PHY-MAG-04-0001]，不要引用 [FAKE-9999]。"}}]},
        )

    llm = LlmClient(api_key="test-key", model="qwen-plus", transport=httpx.MockTransport(handler))
    result = generate_chat_reply(
        llm,
        mode="direct",
        messages=[{"role": "user", "content": "带电粒子在磁场里怎么走"}],
        subject="physics_high",
        retrievals=[chunk()],
    )
    assert result["model"] == "qwen-plus"
    assert result["citations"] == ["PHY-MAG-04-0001"]


def test_chat_llm_error_falls_back_to_offline_reply():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("boom", request=request)

    llm = LlmClient(api_key="test-key", model="qwen-plus", transport=httpx.MockTransport(handler))
    result = generate_chat_reply(
        llm,
        mode="direct",
        messages=[{"role": "user", "content": "动量守恒条件"}],
        subject="physics_high",
        retrievals=[chunk()],
    )
    assert result["model"] == "offline-direct"
    assert "自查" in result["reply"]


def test_chat_empty_question_uses_default_prompt():
    result = generate_chat_reply(
        LlmClient(mock=True),
        mode="direct",
        messages=[],
        subject="math_high",
        retrievals=[],
    )
    assert result["reply"]
    assert result["citations"] == []
