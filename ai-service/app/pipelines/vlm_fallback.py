from __future__ import annotations

import asyncio
import base64
import json
import logging
import re
from dataclasses import dataclass
from typing import Any, Awaitable, Callable

import cv2
import httpx
import numpy as np

from app.pipelines.ocr_adapter import (
    VLM_MAX_PER_PAGE,
    VLM_MAX_PER_TASK,
    OcrBlock,
    select_vlm_candidates,
)

logger = logging.getLogger(__name__)

VLM_TRANSCRIBE_PROMPT = (
    "你是试卷局部文字与公式转录助手。请忠实转录图中出现的印刷体和手写体文字，"
    "所有数学/物理/化学公式统一使用标准 LaTeX 行内格式（$...$）。"
    "严禁解题、严禁补充图中不存在的内容，只直接输出转录后的纯文本。"
)

# 单题精读：同一块裁切里既有印刷题干也有手写作答，必须分开返回，否则作答会被并进题干、
# 下游「作答召回」永远上不去（评测集 answered 上仅 0.68）。
VLM_QUESTION_PROMPT = (
    "你是试卷单题区域的转录助手。图中可能同时包含印刷体题干与手写作答。"
    '请严格只输出一个 JSON 对象：{"stem": "...", "answer": "..."}。'
    "stem 只放印刷体题干（含题号），answer 只放学生手写的作答内容（含解答过程）。"
    "若该题没有手写作答，answer 输出空字符串。"
    "所有数学/物理/化学/电路公式与特殊符号（分数、根号、上下标、积分、偏导、向量、希腊字母、≥、≤、≠、±、⇒ 等）"
    "统一使用标准 LaTeX 行内格式（$...$），JSON 字符串中的反斜杠请规范转义（如 \\\\frac、\\\\sqrt、\\\\theta）。"
    "严禁解题、严禁补充图中不存在的内容，不要输出 JSON 以外的任何文字。"
)


@dataclass(frozen=True)
class VlmCandidate:
    block: OcrBlock
    crop: np.ndarray


@dataclass
class VlmRefinement:
    block: OcrBlock
    vlm_text: str | None
    adopted: bool
    needs_review: bool
    edit_ratio: float
    review_reason: str | None = None


_LATEX_FORMULA_RE = re.compile(
    r"(\$[^$\n]+\$|\\(?:frac|sqrt|int|iint|sum|prod|lim|partial|nabla|vec|bar|hat|alpha|beta|gamma|delta|theta|lambda|mu|pi|rho|sigma|phi|omega|Omega|Delta|Sigma|infty|pm|mp|le|leq|ge|geq|ne|neq|approx|equiv|times|div|cdot|perp|parallel|angle|circ|Rightarrow|rightarrow|to|forall|exists|in|notin|subset|cup|cap)\b|[A-Za-z0-9)\]]\^\{?[A-Za-z0-9+-]+\}?|[A-Za-z]\s*_\s*\{?[A-Za-z0-9]+\}?)"
)

_LATEX_N_CMD_RE = re.compile(
    r"^(?:abla|eq(?![A-Za-z])|e(?![A-Za-z])|u(?![A-Za-z])|otin(?![A-Za-z])|ot(?![A-Za-z])|eg(?![A-Za-z])|i(?![A-Za-z])|atural|ewline|exists|leq|geq)"
)
_CTRL_LATEX_RE = re.compile(
    r"([\x08])(?=(?:eta|egin|ar|inom|ig|old|ox|ackslash|mod|ot|f(?![A-Za-z])))"
    r"|([\x0c])(?=(?:rac|orall|loor|lat))"
    r"|([\r])(?=(?:ight|ho|angle|floor|ceil|m(?![A-Za-z])))"
)
_TAB_LATEX_RE = re.compile(
    r"\t(?=(?:imes|heta|ext|au|an|op|riangle|ilde|o(?![A-Za-z])|frac|extbf|extit|herefore))"
)


def _sanitize_json_latex(raw: str) -> str:
    """在 json.loads 前修复单反斜杠 LaTeX 转义，防止 \\frac/\\theta/\\sqrt 等被吞成控制符或触发解码失败。"""
    out: list[str] = []
    pos = 0
    while pos < len(raw):
        idx = raw.find("\\", pos)
        if idx < 0:
            out.append(raw[pos:])
            break
        out.append(raw[pos:idx])
        if idx + 1 >= len(raw):
            out.append("\\\\")
            break
        esc = raw[idx + 1]
        after = raw[idx + 2 :]
        if esc in ("\\", '"', "/"):
            out.append("\\" + esc)
            pos = idx + 2
        elif esc == "u":
            if len(after) >= 4 and all(ch in "0123456789abcdefABCDEF" for ch in after[:4]):
                out.append("\\u")
            else:
                out.append("\\\\u")
            pos = idx + 2
        elif esc in ("b", "f", "r", "t"):
            if after[:1].isalpha():
                out.append("\\\\" + esc)
            else:
                out.append("\\" + esc)
            pos = idx + 2
        elif esc == "n":
            if _LATEX_N_CMD_RE.match(after):
                out.append("\\\\n")
            else:
                out.append("\\n")
            pos = idx + 2
        else:
            out.append("\\\\" + esc)
            pos = idx + 2
    return "".join(out)


def _repair_latex_control_chars(text: str) -> str:
    """兜底恢复已落入字符串中的 LaTeX 控制符（\\x08→\\b、\\x0c→\\f、\\r→\\r、\\t→\\t）。"""
    if not text:
        return text
    ctrl_map = {"\x08": "\\b", "\x0c": "\\f", "\r": "\\r"}
    repaired = _CTRL_LATEX_RE.sub(
        lambda m: ctrl_map[m.group(1) or m.group(2) or m.group(3)], text
    )
    return _TAB_LATEX_RE.sub(lambda _m: "\\t", repaired)


def _question_text(value: object, depth: int = 0) -> str:
    if isinstance(value, str):
        return value.strip()
    if depth >= 8:
        return ""
    if isinstance(value, dict):
        for key in ("text", "stem", "content", "question", "answer"):
            text = _question_text(value.get(key), depth + 1)
            if text:
                return text
    if isinstance(value, list):
        return "\n".join(text for item in value if (text := _question_text(item, depth + 1)))
    return ""


def parse_question_parts(content: str | None) -> dict[str, str]:
    """解析单题精读的 JSON 输出；模型偶尔不按 JSON 返回时，整体当题干、作答留空。"""
    if not content:
        return {}
    raw = content.strip()
    if raw.startswith("```"):
        raw = raw.strip("`").strip()
        if raw.lower().startswith("json"):
            raw = raw[4:].strip()
    start, end = raw.find("{"), raw.rfind("}")
    if start >= 0 and end > start:
        snippet = raw[start : end + 1]
        data = None
        for candidate in (snippet, _sanitize_json_latex(snippet)):
            try:
                parsed = json.loads(candidate)
                if isinstance(parsed, dict):
                    data = parsed
                    break
            except Exception:  # noqa: BLE001 - 优先按 LaTeX 单反斜杠修复后解析，失败再回退原始 JSON
                data = None
        if isinstance(data, dict):
            stem = _repair_latex_control_chars(_question_text(data.get("stem") or data.get("question")))
            answer = _repair_latex_control_chars(_question_text(data.get("answer")))
            return {
                "stem": OpenAIVisionVlmClient._normalize_latex(stem) if stem else "",
                "answer": OpenAIVisionVlmClient._normalize_latex(answer) if answer else "",
            }
    cleaned = _repair_latex_control_chars(raw)
    return {"stem": OpenAIVisionVlmClient._normalize_latex(cleaned), "answer": ""}


def has_latex_formula(text: str | None) -> bool:
    """判断 VLM 转录结果中是否包含可渲染的数学公式/上下标标记。"""
    if not text:
        return False
    return bool(_LATEX_FORMULA_RE.search(text))


def normalize_text(text: str) -> str:
    return "".join(text.split())


def edit_distance_ratio(left: str, right: str) -> float:
    """归一化编辑距离，范围 0–1。"""
    a, b = normalize_text(left), normalize_text(right)
    if not a and not b:
        return 0.0
    if not a or not b:
        return 1.0

    previous = list(range(len(b) + 1))
    for i, char_a in enumerate(a, start=1):
        current = [i]
        for j, char_b in enumerate(b, start=1):
            cost = 0 if char_a == char_b else 1
            current.append(min(current[j - 1] + 1, previous[j] + 1, previous[j - 1] + cost))
        previous = current
    return previous[-1] / max(len(a), len(b))


def build_candidates(
    image: np.ndarray,
    blocks: list[OcrBlock],
    formula_enhance: bool = False,
    per_page_limit: int = VLM_MAX_PER_PAGE,
    per_task_limit: int = VLM_MAX_PER_TASK,
) -> list[VlmCandidate]:
    """按置信度（及可选公式增强）筛选并裁剪区域，默认每页 3 块 / 整卷 5 块，可按配置放宽。"""
    selected = select_vlm_candidates(
        blocks,
        per_page_limit=max(1, int(per_page_limit)),
        per_task_limit=max(1, int(per_task_limit)),
        formula_enhance=formula_enhance,
    )
    height, width = image.shape[:2]
    candidates: list[VlmCandidate] = []
    for block in selected:
        x1, y1, x2, y2 = block.bbox
        left = max(0, min(int(x1), width))
        top = max(0, min(int(y1), height))
        right = max(0, min(int(x2), width))
        bottom = max(0, min(int(y2), height))
        if right <= left or bottom <= top:
            continue
        candidates.append(VlmCandidate(block=block, crop=image[top:bottom, left:right].copy()))
    return candidates[: max(1, int(per_task_limit))]


async def refine_with_vlm(
    candidates: list[VlmCandidate],
    vlm_call: Callable[[np.ndarray], Awaitable[str | None]],
    concurrency: int = 5,
    timeout: float = 6.0,
    distance_threshold: float = 0.5,
    max_candidates: int = VLM_MAX_PER_TASK,
) -> list[VlmRefinement]:
    """并发复核低置信区域。冲突时保留原 OCR 文本并标记 needs_review。"""
    limit = max(1, int(max_candidates))
    if len(candidates) > limit:
        raise ValueError(f"VLM candidates exceed hard limit {limit}")

    semaphore = asyncio.Semaphore(max(1, concurrency))

    async def run(candidate: VlmCandidate) -> VlmRefinement:
        async with semaphore:
            try:
                vlm_text = await asyncio.wait_for(vlm_call(candidate.crop), timeout=timeout)
            except Exception:
                return VlmRefinement(candidate.block, None, False, True, 1.0, review_reason="vlm_failed")

        if not vlm_text:
            return VlmRefinement(candidate.block, None, False, True, 1.0, review_reason="vlm_failed")

        ratio = edit_distance_ratio(candidate.block.text, vlm_text)
        if ratio <= distance_threshold:
            return VlmRefinement(candidate.block, vlm_text, True, False, ratio, review_reason=None)
        if has_latex_formula(vlm_text):
            # 公式/手写场景下本地 OCR 常为乱码，编辑距离高恰恰说明 VLM 还原了 LaTeX：
            # 优先采用可读公式并保留原始 OCR，同时标 needs_review 待人工确认。
            return VlmRefinement(
                candidate.block, vlm_text, True, True, ratio, review_reason="vlm_formula_conflict"
            )
        return VlmRefinement(
            candidate.block, vlm_text, False, True, ratio, review_reason="vlm_conflict"
        )

    return list(await asyncio.gather(*(run(candidate) for candidate in candidates)))


def encode_crop_data_url(crop: np.ndarray) -> str:
    """将 OpenCV BGR 裁剪图编码为 OpenAI Vision 兼容 JPEG base64 Data URI。"""
    ok, buf = cv2.imencode(".jpg", crop, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
    if not ok:
        raise ValueError("failed to encode VLM crop to JPEG")
    b64 = base64.b64encode(buf.tobytes()).decode("ascii")
    return f"data:image/jpeg;base64,{b64}"


class OpenAIVisionVlmClient:
    """OpenAI Vision 兼容视觉复核客户端（支持阿里云百炼 qwen-vl-plus / 智谱 glm-4v-flash / Ollama）。"""

    def __init__(
        self,
        base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1",
        api_key: str = "",
        model: str = "qwen3.5-ocr",
        timeout: float = 15.0,
        max_crops: int = VLM_MAX_PER_TASK,
        max_crops_per_page: int = VLM_MAX_PER_PAGE,
        formula_enhance: bool = False,
        concurrency: int = 5,
        max_tokens: int = 600,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = (base_url or "https://dashscope.aliyuncs.com/compatible-mode/v1").rstrip("/")
        self.api_key = api_key.strip()
        self.model = model or "qwen3.5-ocr"
        self.timeout = timeout
        # 上限完全由调用方配置决定（来自 Settings），不再被硬编码的 5 块锁死
        self.max_crops = max(1, int(max_crops))
        self.max_crops_per_page = max(1, int(max_crops_per_page))
        self.formula_enhance = bool(formula_enhance)
        self.concurrency = max(1, int(concurrency))
        # 整题精读时裁切区域可能较长，300 token 容易截断；默认提高到 600 并可配置
        self.max_tokens = max(64, int(max_tokens))
        self._transport = transport

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)

    def _new_http_client(self) -> httpx.AsyncClient:
        client_kwargs: dict[str, Any] = {"timeout": self.timeout, "trust_env": False}
        if self._transport is not None:
            client_kwargs["transport"] = self._transport
        return httpx.AsyncClient(**client_kwargs)

    def _build_payload(self, crop: np.ndarray, prompt: str = VLM_TRANSCRIBE_PROMPT) -> dict[str, Any]:
        data_url = encode_crop_data_url(crop)
        payload: dict[str, Any] = {
            "model": self.model,
            "temperature": 0.0,
            "max_tokens": self.max_tokens,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {"url": data_url}},
                    ],
                }
            ],
        }
        if self.model.startswith("qwen3"):
            payload["enable_thinking"] = False
        return payload

    @staticmethod
    def _extract_content(data: dict[str, Any]) -> str | None:
        choices = data.get("choices") or []
        if not choices:
            return None
        content = (choices[0].get("message") or {}).get("content", "")
        if isinstance(content, list):
            parts = [str(p.get("text", "")) for p in content if isinstance(p, dict)]
            content = "".join(parts)
        text = str(content).strip()
        return text or None

    @staticmethod
    def _normalize_latex(text: str) -> str:
        # 统一把模型常返回的 \(...\) / \[...\] 转为通用 $...$ / $$...$$（兼容 KaTeX 与 Obsidian Markdown）
        text = text.replace(r"\(", "$").replace(r"\)", "$")
        return text.replace(r"\[", "$$").replace(r"\]", "$$")

    @classmethod
    def _extract_text(cls, data: dict[str, Any]) -> str | None:
        text = cls._extract_content(data)
        return cls._normalize_latex(text) if text else None

    async def _transcribe_with(
        self,
        client: httpx.AsyncClient,
        crop: np.ndarray,
        prompt: str = VLM_TRANSCRIBE_PROMPT,
    ) -> str | None:
        if not self.enabled:
            return None
        headers = {"Authorization": f"Bearer {self.api_key}"}
        resp = await client.post(
            f"{self.base_url}/chat/completions", json=self._build_payload(crop, prompt), headers=headers
        )
        resp.raise_for_status()
        return self._extract_text(resp.json())

    async def _read_question_with(self, client: httpx.AsyncClient, crop: np.ndarray) -> dict[str, str]:
        """单题精读：一次外呼同时拿回题干与手写作答，避免作答被并进题干。"""
        if not self.enabled:
            return {}
        headers = {"Authorization": f"Bearer {self.api_key}"}
        resp = await client.post(
            f"{self.base_url}/chat/completions",
            json=self._build_payload(crop, VLM_QUESTION_PROMPT),
            headers=headers,
        )
        resp.raise_for_status()
        return parse_question_parts(self._extract_content(resp.json()))

    async def transcribe_crop(self, crop: np.ndarray) -> str | None:
        if not self.enabled:
            return None
        async with self._new_http_client() as http_client:
            return await self._transcribe_with(http_client, crop)

    def transcribe_crops(self, crops: list[np.ndarray], concurrency: int = 3) -> list[str | None]:
        """整批裁剪共用同一个 HTTP 连接池（复用 TCP/TLS），避免逐块新建客户端。"""
        if not self.enabled or not crops:
            return [None] * len(crops)

        async def run() -> list[str | None]:
            async with self._new_http_client() as http_client:
                return await _transcribe_many(
                    lambda crop: self._transcribe_with(http_client, crop),
                    crops,
                    self.timeout,
                    concurrency,
                )

        return _run_coroutine(run())

    def transcribe_question_crops(
        self, crops: list[np.ndarray], concurrency: int = 3
    ) -> list[dict[str, str]]:
        """单题精读批处理：每块返回 {stem, answer}，共用同一连接池。"""
        if not self.enabled or not crops:
            return [{} for _ in crops]

        async def run() -> list[dict[str, str]]:
            async with self._new_http_client() as http_client:
                reads = await _transcribe_many(
                    lambda crop: self._read_question_with(http_client, crop),
                    crops,
                    self.timeout,
                    concurrency,
                )
                return [read or {} for read in reads]

        return _run_coroutine(run())

    async def refine_batch(self, candidates: list[VlmCandidate]) -> list[VlmRefinement]:
        """同一批复核共享一个 HTTP 连接池。"""
        async with self._new_http_client() as http_client:
            return await refine_with_vlm(
                candidates,
                lambda crop: self._transcribe_with(http_client, crop),
                concurrency=self.concurrency,
                timeout=self.timeout,
                max_candidates=self.max_crops,
            )

    def refine_blocks_sync(
        self,
        image: np.ndarray,
        blocks: list[OcrBlock],
    ) -> tuple[list[OcrBlock], dict[str, Any]]:
        """同步封装低置信裁剪复核：供编排主流程调用，未配密钥时原样透传。"""
        if not self.enabled or not blocks:
            return list(blocks), {"enabled": self.enabled, "checked": 0, "adopted": 0, "review_flagged": 0}

        candidates = build_candidates(
            image,
            blocks,
            formula_enhance=self.formula_enhance,
            per_page_limit=self.max_crops_per_page,
            per_task_limit=self.max_crops,
        )[: self.max_crops]
        if not candidates:
            return list(blocks), {"enabled": True, "checked": 0, "adopted": 0, "review_flagged": 0}

        try:
            refinements = _run_coroutine(self.refine_batch(candidates))
        except Exception as exc:
            logger.warning("VLM 复核异常，保留原始 OCR 文本: %s", exc)
            return list(blocks), {"enabled": True, "checked": len(candidates), "adopted": 0, "review_flagged": len(candidates)}

        by_key = {(r.block.page_no, r.block.bbox, r.block.text): r for r in refinements}
        updated: list[OcrBlock] = []
        adopted = 0
        flagged = 0
        for blk in blocks:
            ref = by_key.get((blk.page_no, blk.bbox, blk.text))
            if ref and ref.adopted and ref.vlm_text:
                adopted += 1
                if ref.needs_review:
                    flagged += 1
                    updated.append(
                        OcrBlock(
                            text=ref.vlm_text,
                            bbox=blk.bbox,
                            confidence=blk.confidence,
                            page_no=blk.page_no,
                            # VLM 结果已自带 $...$ 定界符，清掉旧 latex 防止上游优先用回过期公式
                            latex=None,
                            vlm_candidate=ref.vlm_text,
                            ocr_raw_text=blk.text,
                            needs_review=True,
                            review_reason=ref.review_reason,
                            vlm_edit_ratio=round(ref.edit_ratio, 3),
                        )
                    )
                else:
                    updated.append(
                        OcrBlock(
                            text=ref.vlm_text,
                            bbox=blk.bbox,
                            confidence=max(blk.confidence, 0.85),
                            page_no=blk.page_no,
                            latex=None,
                        )
                    )
            else:
                if ref and ref.needs_review:
                    flagged += 1
                if ref:
                    updated.append(
                        OcrBlock(
                            text=blk.text,
                            bbox=blk.bbox,
                            confidence=blk.confidence,
                            page_no=blk.page_no,
                            latex=blk.latex,
                            vlm_candidate=ref.vlm_text,
                            ocr_raw_text=blk.text,
                            needs_review=bool(ref.needs_review),
                            review_reason=ref.review_reason,
                            vlm_edit_ratio=round(ref.edit_ratio, 3),
                        )
                    )
                else:
                    updated.append(blk)

        return updated, {
            "enabled": True,
            "model": self.model,
            "checked": len(refinements),
            "adopted": adopted,
            "review_flagged": flagged,
        }

async def _transcribe_many(
    transcribe,
    crops: list["np.ndarray"],
    timeout: float,
    concurrency: int = 3,
) -> list[str | None]:
    semaphore = asyncio.Semaphore(max(1, concurrency))

    async def one(crop):
        async with semaphore:
            try:
                return await asyncio.wait_for(transcribe(crop), timeout=timeout)
            except Exception as exc:  # noqa: BLE001 - 单块失败不影响整页
                logger.warning("VLM 精读单块失败: %s", exc)
                return None

    return list(await asyncio.gather(*(one(crop) for crop in crops)))


def _run_coroutine(coro):
    try:
        asyncio.get_running_loop()
        in_loop = True
    except RuntimeError:
        in_loop = False
    if not in_loop:
        return asyncio.run(coro)
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


def precise_read_questions(
    client: "OpenAIVisionVlmClient",
    image: "np.ndarray",
    boxes: list[tuple[int, int, int, int]],
    concurrency: int = 3,
    max_questions: int = 0,
) -> list[dict[str, str] | None]:
    """精档：对每道题的裁切区域整块调用视觉模型，一次同时取回题干与手写作答。

    ``max_questions`` > 0 时只精读前 N 题，超出部分返回 None（保留原 OCR 文本），用于控制整卷外呼预算。
    """
    if not client.enabled or not boxes:
        return [None] * len(boxes)
    height, width = image.shape[:2]
    crops: list[np.ndarray] = []
    for x1, y1, x2, y2 in boxes:
        left, top = max(0, int(x1)), max(0, int(y1))
        right, bottom = min(width, int(x2)), min(height, int(y2))
        if right - left < 8 or bottom - top < 8:
            crops.append(np.zeros((0, 0, 3), dtype=image.dtype))
        else:
            crops.append(image[top:bottom, left:right])

    limit = int(max_questions or 0)
    results: list[dict[str, str] | None] = [None] * len(boxes)
    if limit > 0:
        target_indices = list(range(min(limit, len(boxes))))
    else:
        target_indices = list(range(len(boxes)))
    target_crops = [crops[i] for i in target_indices]
    valid_indices = [i for i, crop in zip(target_indices, target_crops) if crop.size]
    if not valid_indices:
        return results

    if hasattr(client, "transcribe_question_crops"):
        reads = client.transcribe_question_crops(
            [crops[i] for i in valid_indices], concurrency=concurrency
        )
    else:  # 兼容只实现 transcribe_crops 的测试替身
        texts = _run_coroutine(
            _transcribe_many(client.transcribe_crop, [crops[i] for i in valid_indices], client.timeout, concurrency)
        )
        reads = [parse_question_parts(text) if text else {} for text in texts]
    for index, read in zip(valid_indices, reads):
        if read and (read.get("stem") or read.get("answer")):
            results[index] = read
    return results
