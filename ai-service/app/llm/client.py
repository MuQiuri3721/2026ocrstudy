from __future__ import annotations

import json
import logging

import httpx

from app.llm.prompts import build_retry_prompt, build_user_prompt
from app.rag.index_reader import RetrievedChunk

logger = logging.getLogger(__name__)


class LlmClient:
    """OpenAI 兼容客户端：DeepSeek / Ollama / vLLM 均可；无 Key 时使用离线 mock。"""

    def __init__(
        self,
        base_url: str = "",
        api_key: str = "",
        model: str = "deepseek-chat",
        mock: bool = True,
        timeout: float = 15.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.mock = mock or not api_key
        self.timeout = timeout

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
            "max_tokens": 600,
            "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": prompt}],
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(f"{self.base_url}/chat/completions", json=payload, headers=headers)
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
        return json.loads(content)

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
