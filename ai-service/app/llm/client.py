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
        second = retrievals[1] if len(retrievals) > 1 else first
        chunk_code = first.chunk_code if first else "CHK-0000"
        basis = first.content if first else "暂无知识卡片"
        basis_alt = second.content if second else basis
        topic = (stem or "当前考点").strip().replace("\n", " ")[:26]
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
                {
                    "stem": f"【基础复现】结合核心定义判断：针对「{topic}」，写出解题第一步必须验证的前提条件与核心公式。",
                    "answer": f"先确认题设满足定义域/适用条件，再套用核心结论：{basis[:55]}",
                    "explanation": basis[:90],
                },
                {
                    "stem": f"【条件逆向】若将原题「{topic}」中的已知条件与待求目标互换，请重新列式并讨论临界情况。",
                    "answer": "逆向反推时需按等式/不等式等价变形，并对边界点单独代入检验。",
                    "explanation": f"可对照相关结论核查逆命题是否成立：{basis_alt[:80]}",
                },
                {
                    "stem": f"【易错防坑】请找出求解「{topic}」时最易遗漏的边界或符号陷阱，并给出一条自查反例。",
                    "answer": "重点检查正负号、开闭区间端点、分母非零与定义域限制，避免增根/漏解。",
                    "explanation": f"回归依据：{basis[:80]}；建议代入特殊值快速排除边界错误。",
                },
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
    from app.pipelines.vlm_fallback import _repair_latex_control_chars, _sanitize_json_latex

    for cand in candidates:
        for attempt_text in (cand, _sanitize_json_latex(cand)):
            try:
                parsed = json.loads(attempt_text)
                if not isinstance(parsed, dict):
                    raise json.JSONDecodeError("expected JSON object", attempt_text, 0)
                return _repair_dict_strings(parsed, _repair_latex_control_chars)
            except json.JSONDecodeError as exc:
                last_err = exc
    assert last_err is not None
    raise last_err


def _repair_dict_strings(obj: object, repair_fn) -> object:
    if isinstance(obj, str):
        return repair_fn(obj)
    if isinstance(obj, list):
        return [_repair_dict_strings(item, repair_fn) for item in obj]
    if isinstance(obj, dict):
        return {k: _repair_dict_strings(v, repair_fn) for k, v in obj.items()}
    return obj
