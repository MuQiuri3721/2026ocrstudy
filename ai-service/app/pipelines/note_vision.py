"""手写笔记识别：整页分块 + 视觉模型 + 失控护栏。

为什么分块：
- 4K 手机照片整页缩到 1600 长边后，手写字细节损失大；
- 单次要求模型输出整页 LaTeX 时，qwen3.5-ocr 偶发"刷 \\quad"中途失控，后半页直接丢失。

护栏：
- 输出过短 / \\quad 连续 / 整行重复 / 非法命令 → 判定不稳定；
- 不稳定则把该段再对半切重试，仍失败回退另一个 OCR 模型；
- 合并后做选项同质化检测（A/B/C/D 识别成同一公式会让选择题答案全错）。
"""

from __future__ import annotations

import asyncio
import base64
import difflib
import re
import time
from collections import Counter
from pathlib import Path

import cv2
import httpx
import numpy as np

from app.core.config import settings

NOTE_PROMPT = (
    "请完整识别这段手写笔记：保留标题、分点和小标题的层级；"
    "数学公式、矩阵与行列式统一用标准 LaTeX 表示（行内用 $...$，独立块级公式与 \\begin{array}/\\begin{matrix} 一律用 $$...$$ 包裹）。"
    "忽略页眉页脚中的网站网址、Telegram/微信公众号/扫描全能王等水印文字。"
    "只输出识别结果，不要解释或总结。"
)

MAX_SIDE = 1600
OVERLAP_RATIO = 0.08
MIN_SEGMENT_PX = 400
MAX_TOKENS = 1800


def _resolve_note_path(file_path: str) -> Path | None:
    """同时兼容绝对路径、uploads/ 相对路径与 data 根相对路径。"""
    if not file_path:
        return None
    candidate = Path(file_path)
    if candidate.is_absolute():
        return candidate if candidate.is_file() else None
    data_dir = Path(getattr(settings, "data_dir", "./data"))
    roots = [data_dir, data_dir / "uploads", Path(".")]
    for base in roots:
        resolved = (base / file_path).resolve()
        if resolved.is_file():
            return resolved
    return None


def _read_pages(path: Path) -> list[np.ndarray]:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        from app.pipelines.pdf_loader import load_pdf

        return [page.image for page in load_pdf(path, dpi=150)]
    data = np.fromfile(str(path), dtype=np.uint8)
    image = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f"无法读取图片: {path.name}")
    return [image]


def _split_page(image: np.ndarray, parts: int) -> list[np.ndarray]:
    height = image.shape[0]
    if parts <= 1 or height < MIN_SEGMENT_PX * 2:
        return [image]
    parts = max(1, min(parts, max(1, height // MIN_SEGMENT_PX)))
    step = height / parts
    overlap = int(height * OVERLAP_RATIO)
    segments: list[np.ndarray] = []
    for index in range(parts):
        top = max(0, int(index * step) - overlap)
        bottom = min(height, int((index + 1) * step) + overlap)
        if bottom - top >= 80:
            segments.append(image[top:bottom])
    return segments or [image]


def _encode(image: np.ndarray) -> str:
    if image is None or not isinstance(image, np.ndarray) or image.size == 0:
        raise ValueError("空图像无法编码")
    height, width = image.shape[:2]
    scale = min(1.0, MAX_SIDE / max(1, height, width))
    if scale < 1.0:
        new_w = max(1, int(width * scale))
        new_h = max(1, int(height * scale))
        image = cv2.resize(image, (new_w, new_h), interpolation=cv2.INTER_AREA)
    ok, buffer = cv2.imencode(".jpg", image, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
    if not ok:
        raise ValueError("图像编码失败")
    return "data:image/jpeg;base64," + base64.b64encode(buffer.tobytes()).decode("ascii")


_WATERMARK_ONLY_RE = re.compile(
    r"^\s*(?:#+\s*)?(?:telegram\s*[:：]\s*\S+|https?://\S+|t\.me/\S+|www\.\S+|(?:扫描全能王|camscanner)[^\n]*)\s*$",
    re.IGNORECASE,
)


def _clean(text: str) -> str:
    text = (text or "").strip()
    text = re.sub(r"^```[a-zA-Z]*\s*\n?", "", text)
    text = re.sub(r"\n?```\s*$", "", text)
    lines = [line for line in text.splitlines() if not _WATERMARK_ONLY_RE.match(line)]
    return "\n".join(lines).strip()


def instability_reason(text: str) -> str:
    """返回不稳定原因；空串表示通过。"""
    body = _clean(text)
    if len(body) < 12:
        return "输出过短"
    if body.count("\\quad") > 5:
        return "重复 \\quad 失控"
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    if len(lines) >= 8:
        top = Counter(lines).most_common(1)[0][1]
        if top / len(lines) > 0.5:
            return "整行重复"
    if re.search(r"\\x(?![a-zA-Z])", body):
        return "非法命令 \\x"
    return ""


def _option_warnings(markdown: str) -> list[str]:
    options = re.findall(r"(?m)^\s*([A-D])\s*[.．、]\s*(.+?)\s*$", markdown)
    seen: dict[str, set[str]] = {}
    for letter, body in options:
        key = re.sub(r"\s+", "", body)
        if len(key) < 4:
            continue
        seen.setdefault(key, set()).add(letter)
    duplicated = sum(1 for letters in seen.values() if len(letters) >= 3)
    return ["检测到多个选项内容相同，选择题答案可能不可靠，建议人工校对"] if duplicated else []


_SEAM_SKIP_TOKENS = {"", "$$", r"\begin{aligned}", r"\end{aligned}", r"\begin{cases}", r"\end{cases}"}


def _norm_seam_line(line: str) -> str:
    """归一化中缝比对文本：去掉空白、$ 与常规中英文标点。"""
    stripped = line.strip()
    if stripped in _SEAM_SKIP_TOKENS:
        return ""
    return re.sub(r"[\s$.,:;!?，。：；！？、()（）\[\]{}]", "", stripped)


def _merge(segments: list[str]) -> str:
    merged: list[str] = []
    for segment in segments:
        lines = [line for line in _clean(segment).splitlines() if line.strip()]
        if not lines:
            continue
        if merged:
            tail = merged[-8:]
            head = lines[:8]
            overlap = 0
            for size in range(min(len(tail), len(head)), 0, -1):
                if [line.strip() for line in tail[-size:]] == [line.strip() for line in head[:size]]:
                    overlap = size
                    break
            if overlap == 0:
                norm_tail = [_norm_seam_line(line) for line in tail]
                last_match_idx = -1
                for h_idx, h_line in enumerate(head):
                    h_norm = _norm_seam_line(h_line)
                    if len(h_norm) < 4:
                        continue
                    for t_norm in norm_tail:
                        if len(t_norm) < 4:
                            continue
                        if h_norm == t_norm or difflib.SequenceMatcher(None, t_norm, h_norm).ratio() >= 0.80:
                            last_match_idx = h_idx
                            break
                if last_match_idx >= 0:
                    overlap = last_match_idx + 1
            lines = lines[overlap:]
        merged.extend(lines)
    return "\n".join(merged).strip()


async def _call_model(client: httpx.AsyncClient, model: str, data_url: str, timeout: float) -> str:
    resolved_key = (getattr(settings, "vlm_api_key", "") or getattr(settings, "llm_api_key", "") or "").strip()
    payload: dict = {
        "model": model,
        "temperature": 0.0,
        "max_tokens": MAX_TOKENS,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": data_url}},
                    {"type": "text", "text": NOTE_PROMPT},
                ],
            }
        ],
    }
    if model.startswith("qwen3"):
        payload["enable_thinking"] = False
    resp = await client.post(
        f"{settings.vlm_base_url.rstrip('/')}/chat/completions",
        json=payload,
        headers={"Authorization": f"Bearer {resolved_key}"},
        timeout=timeout,
    )
    resp.raise_for_status()
    data = resp.json()
    choices = data.get("choices") or []
    if not choices:
        return ""
    content = (choices[0].get("message") or {}).get("content", "")
    if isinstance(content, list):
        content = "".join(str(part.get("text", "")) for part in content if isinstance(part, dict))
    return str(content)


async def _recognize_segment(
    client: httpx.AsyncClient,
    image: np.ndarray,
    depth: int,
    stats: dict,
    timeout: float,
) -> str:
    model = getattr(settings, "note_vlm_model", "qwen3.5-ocr")
    fallback = getattr(settings, "note_vlm_fallback_model", "qwen3.5-plus")
    text = await _call_model(client, model, _encode(image), timeout)
    reason = instability_reason(text)
    if not reason:
        return _clean(text)

    stats["retries"] += 1
    stats["reasons"].append(reason)
    # 再对半切一层，降低单次输出长度
    if depth < 2 and image.shape[0] >= MIN_SEGMENT_PX * 2:
        halves = _split_page(image, 2)
        if len(halves) > 1:
            stats["segments"] += len(halves) - 1
            pieces = [
                await _recognize_segment(client, half, depth + 1, stats, timeout)
                for half in halves
            ]
            return _merge(pieces)

    # 收窄到阈值以下仍失败：换模型兜底（纯文本，但不会丢段）
    stats["fallbacks"] += 1
    fallback_text = await _call_model(client, fallback, _encode(image), timeout)
    if instability_reason(fallback_text):
        stats["degraded"] += 1
        return _clean(text)
    return _clean(fallback_text)


async def _recognize_pages_with_local_ocr(pages: list[np.ndarray]) -> str:
    """当未配置视觉模型密钥或远端调用失败时，使用本地 RapidOCR 提取笔记正文。"""
    from app.pipelines.ocr_adapter import _local_adapter

    def _run() -> str:
        adapter = _local_adapter(
            lang=getattr(settings, "paddleocr_lang", "ch"),
            device=getattr(settings, "paddleocr_device", "cpu"),
            version=getattr(settings, "paddleocr_version", "PP-OCRv5"),
            det_model=getattr(settings, "paddleocr_det_model", "PP-OCRv5_mobile_det"),
            rec_model=getattr(settings, "paddleocr_rec_model", "PP-OCRv5_mobile_rec"),
            enable_mkldnn=bool(getattr(settings, "paddleocr_enable_mkldnn", False)),
        )
        page_md: list[str] = []
        for idx, page in enumerate(pages, start=1):
            if hasattr(adapter, "parse_image"):
                result = adapter.parse_image(page, page_no=idx)
            else:
                result = adapter.parse("")
            blocks = sorted(result.blocks or [], key=lambda b: (round(b.bbox[1] / 18.0), b.bbox[0]))
            lines = [b.text.strip() for b in blocks if (b.text or "").strip()]
            if lines:
                body = "\n".join(lines)
                page_md.append(f"## 第 {idx} 页\n\n{body}" if len(pages) > 1 else body)
        return "\n\n".join(page_md).strip()

    return await asyncio.to_thread(_run)


async def recognize_note(
    file_path: str,
    segments_per_page: int = 2,
    timeout: float | None = None,
) -> dict:
    """识别手写笔记，返回 markdown 与质量统计。"""
    started = time.perf_counter()
    path = _resolve_note_path(file_path)
    if path is None:
        return {"markdown": "", "stats": {"error": "文件不存在"}, "warnings": []}

    timeout = float(timeout or getattr(settings, "note_vlm_timeout_sec", 60))
    max_segments = int(getattr(settings, "note_max_segments", 12))
    api_key = (getattr(settings, "vlm_api_key", "") or getattr(settings, "llm_api_key", "") or "").strip()
    stats = {
        "segments": 0,
        "retries": 0,
        "fallbacks": 0,
        "degraded": 0,
        "reasons": [],
        "model": settings.note_vlm_model,
    }

    pages = await asyncio.to_thread(_read_pages, path)
    warnings: list[str] = []
    markdown = ""

    if api_key:
        page_texts: list[str] = []
        async with httpx.AsyncClient(trust_env=False) as client:
            for page in pages:
                try:
                    pieces: list[str] = []
                    for segment in _split_page(page, segments_per_page)[:max_segments]:
                        stats["segments"] += 1
                        pieces.append(await _recognize_segment(client, segment, 0, stats, timeout))
                    page_texts.append(_merge(pieces))
                except Exception:  # noqa: BLE001 - 单页超时/异常回退本地 OCR，保留已成功页
                    stats["fallbacks"] += 1
                    try:
                        local_page = await _recognize_pages_with_local_ocr([page])
                        if local_page:
                            page_texts.append(local_page)
                    except Exception:
                        pass
        markdown = "\n\n".join(text for text in page_texts if text).strip()
        warnings = _option_warnings(markdown)
        if stats["degraded"]:
            warnings.append("部分片段两次识别均不稳定，已保留原始输出，建议人工校对")

    if not markdown:
        try:
            local_md = await _recognize_pages_with_local_ocr(pages)
        except Exception:  # noqa: BLE001
            local_md = ""
        if local_md:
            markdown = local_md
            stats["model"] = "rapidocr-local"
            stats["segments"] = max(stats["segments"], len(pages))
            warnings.append("当前使用本地光学识别引擎提取笔记正文，复杂公式或潦草字迹可在源码区微调后保存")
        else:
            stats["model"] = "rapidocr-local"
            stats["segments"] = max(stats["segments"], len(pages))
            warnings.append("未识别到清晰文字，可切换至「源码（可编辑）」直接录入并保存")

    stats["elapsedMs"] = int((time.perf_counter() - started) * 1000)
    stats["chars"] = len(markdown)
    return {"markdown": markdown, "stats": stats, "warnings": warnings}
