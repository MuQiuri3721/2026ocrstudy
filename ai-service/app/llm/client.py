from __future__ import annotations

import json
import logging
import os
import re

import httpx

from app.llm.prompts import build_retry_prompt, build_user_prompt
from app.rag.index_reader import RetrievedChunk

logger = logging.getLogger(__name__)


class LlmClient:
    """OpenAI 兼容客户端：阿里云百炼 Qwen / DeepSeek / 智谱 GLM / Ollama / vLLM 均可；无 Key 时使用离线 mock。"""

    def __init__(
        self,
        base_url: str = "",
        api_key: str = "",
        model: str = "qwen-plus",
        mock: bool = False,
        timeout: float = 20.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.api_key = (api_key or "").strip()
        self.model = model or "qwen-plus"
        default_url = (
            "https://api.deepseek.com/v1"
            if "deepseek" in self.model.lower()
            else "https://dashscope.aliyuncs.com/compatible-mode/v1"
        )
        self.base_url = (base_url or default_url).rstrip("/")
        # LLM_DISABLED=1 用于离线基准/回归：不发起任何外呼，直接走确定性 mock
        self.mock = bool(mock) or not self.api_key or os.environ.get("LLM_DISABLED") == "1"
        self.timeout = timeout
        self._transport = transport

    def analyze(
        self,
        stem: str,
        retrievals: list[RetrievedChunk],
        retry_errors: list[str] | None = None,
        subject: str | None = None,
    ) -> dict:
        if self.mock:
            return self._mock_response(stem, retrievals)
        prompt = (
            build_retry_prompt(stem, retrievals, retry_errors, subject)
            if retry_errors
            else build_user_prompt(stem, retrievals, subject)
        )
        payload = {
            "model": self.model,
            "temperature": 0.2,
            "max_tokens": 1800,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": prompt}],
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        client_kwargs: dict = {"timeout": self.timeout, "trust_env": False}
        if self._transport is not None:
            client_kwargs["transport"] = self._transport
        with httpx.Client(**client_kwargs) as client:
            response = client.post(f"{self.base_url}/chat/completions", json=payload, headers=headers)
            if response.status_code == 400 and "response_format" in response.text.lower():
                fallback_payload = {k: v for k, v in payload.items() if k != "response_format"}
                response = client.post(f"{self.base_url}/chat/completions", json=fallback_payload, headers=headers)
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
        return _parse_llm_json(content)

    def _mock_response(self, stem: str, retrievals: list[RetrievedChunk]) -> dict:
        first = retrievals[0] if retrievals else None
        chunk_code = first.chunk_code if first else "CHK-0000"
        basis = first.content if first else "暂无知识卡片"
        return {
            "error_type": "概念混淆",
            "analysis": [
                {
                    "claim_id": "c1",
                    "text": f"题目「{stem[:30]}」的关键在于：{basis[:80]}",
                }
            ],
            "citations": [{"claim_id": "c1", "chunk_codes": [chunk_code]}],
            "variants": [
                {"stem": f"变式一（同知识点）：{stem[:24]} 的条件改为逆向求解。", "answer": "见解析", "explanation": basis[:60]},
                {"stem": f"变式二（同知识点）：{stem[:24]} 增加一个限制条件。", "answer": "见解析", "explanation": basis[:60]},
                {"stem": f"变式三（同知识点）：{stem[:24]} 改为证明题。", "answer": "见解析", "explanation": basis[:60]},
            ],
        }


def _parse_llm_json(content: str) -> dict:
    """容错解析模型返回的 JSON，兼容 ```json ... ``` 包裹与未转义 LaTeX 反斜杠。"""
    text = (content or "").strip()
    if text.startswith("```"):
        # 只按 \n 切分：str.splitlines() 会把 JSON 字符串内的 U+0085/U+2028 等
        # Unicode 行分隔符也当换行，导致合法 JSON 被拆坏
        lines = text.split("\n")
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()

    candidates = [text]
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        sub = text[start : end + 1]
        if sub != text:
            candidates.append(sub)

    last_err: Exception | None = None
    for cand in candidates:
        try:
            return json.loads(cand)
        except json.JSONDecodeError as exc:
            last_err = exc
            # 修复模型在 JSON 字符串中直接写 \frac / \ln / \Delta 等单反斜杠 LaTeX
            repaired = re.sub(r'\\(?!["\\/bfnrtu])', r"\\\\", cand)
            try:
                return json.loads(repaired)
            except json.JSONDecodeError as exc2:
                last_err = exc2
    assert last_err is not None
    raise last_err
