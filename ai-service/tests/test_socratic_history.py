import json
import time

import httpx
from fastapi.testclient import TestClient

from app.api import internal
from app.api.main import app
from app.core.security import sign
from app.llm.client import LlmClient
from app.llm.socratic import generate_socratic_hint


def _history() -> list[dict]:
    return [
        {"role": "user", "content": "我先看了定义域，但不确定边界怎么取。"},
        {"role": "assistant", "content": "先圈出题干限定条件，再判断定义域端点是否可取。"},
        {"role": "user", "content": "端点看起来可取，但代入后结果不对。"},
    ]


def test_offline_hint_knows_round_count():
    result = generate_socratic_hint(
        LlmClient(mock=True),
        stem="求函数 f(x)=x^2-4x+3 的单调递减区间",
        error_type="概念混淆",
        kp_name="函数单调性",
        step=2,
        history=_history(),
    )

    assert result["roundCount"] == 2
    assert "连续对话 2 轮" in result["guide"]
    assert result["spoilerFree"] is True


def test_llm_messages_include_history():
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["payload"] = json.loads(request.content)
        content = {
            "guide": "结合上一轮，你已经确认端点可取，下一步只列核心关系式。",
            "question": "决定单调区间的临界点在哪里？",
            "focusPoint": "对称轴",
            "citations": [],
            "spoilerFree": True,
        }
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps(content, ensure_ascii=False)}}]})

    llm = LlmClient(
        base_url="https://llm.example/v1",
        api_key="test-key",
        model="qwen-plus",
        transport=httpx.MockTransport(handler),
    )

    result = generate_socratic_hint(
        llm,
        stem="求函数 f(x)=x^2-4x+3 的单调递减区间",
        error_type="概念混淆",
        kp_name="函数单调性",
        step=2,
        user_thought="端点可取，但代入不对",
        history=_history(),
    )

    assert result["roundCount"] == 2
    assert result["model"] == "qwen-plus"
    messages = captured["payload"]["messages"]
    assert len(messages) == 4
    assert [item["role"] for item in messages[:3]] == ["user", "assistant", "user"]
    assert "端点看起来可取" in messages[2]["content"]
    assert "当前阶段：第 2 阶" in messages[-1]["content"]


def test_internal_socratic_accepts_history(monkeypatch):
    class StubPipeline:
        llm = LlmClient(mock=True)

        def _resolve_index(self, subject):
            raise RuntimeError("offline")

    monkeypatch.setattr(internal, "get_default_pipeline", lambda: StubPipeline())
    client = TestClient(app)
    body = json.dumps(
        {
            "stem": "求函数 f(x)=x^2-4x+3 的单调递减区间",
            "subject": "math_high",
            "step": 2,
            "errorType": "概念混淆",
            "kpName": "函数单调性",
            "history": _history(),
        },
        ensure_ascii=False,
    ).encode("utf-8")
    timestamp = str(int(time.time()))
    headers = {
        "Content-Type": "application/json",
        "X-Timestamp": timestamp,
        "X-Sign": sign(timestamp, body),
        "X-Trace-Id": "tr-socratic-history",
    }

    response = client.post("/internal/socratic", content=body, headers=headers)

    assert response.status_code == 200
    data = response.json()
    assert data["roundCount"] == 2
    assert data["step"] == 2
    assert "连续对话 2 轮" in data["guide"]
