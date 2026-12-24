from __future__ import annotations

import base64
import logging
import os
import threading
import time
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path
from typing import Any, Callable, Protocol

import cv2
import httpx
import numpy as np

logger = logging.getLogger(__name__)

ACCEPT_THRESHOLD = 0.92
REVIEW_THRESHOLD = 0.70
FORMULA_ENHANCE_THRESHOLD = 0.90
VLM_MAX_PER_PAGE = 3
VLM_MAX_PER_TASK = 5

_FORMULA_HINT_CHARS = set("=^/∫√∑≤≥≠≈πθαβλμΔΩ²³×÷±∞∈⊂∪∩→")
# 参考 Marker EquationProcessor 的 inline math 判定：补充常见数学符号 Unicode 区段
_MATH_UNICODE_RANGES = (
    (0x2200, 0x22FF),  # Mathematical Operators
    (0x27C0, 0x27EF),  # Miscellaneous Mathematical Symbols-A
    (0x2980, 0x29FF),  # Miscellaneous Mathematical Symbols-B
    (0x2A00, 0x2AFF),  # Supplemental Mathematical Operators
    (0x1D400, 0x1D7FF),  # Mathematical Alphanumeric Symbols
)


def _is_math_unicode(ch: str) -> bool:
    code = ord(ch)
    return any(low <= code <= high for low, high in _MATH_UNICODE_RANGES)


def has_formula_hint(text: str) -> bool:
    """启发式判断文本块是否包含数理公式特征符号（触发低成本 qwen-vl-ocr 精修 LaTeX）。"""
    if not text:
        return False
    if any(ch in _FORMULA_HINT_CHARS for ch in text):
        return True
    math_count = sum(1 for ch in text if _is_math_unicode(ch))
    if math_count >= 1 and math_count / max(1, len(text)) >= 0.02:
        return True
    lowered = text.lower()
    return any(tok in lowered for tok in ("sin", "cos", "tan", "log", "ln", "lim", "f(x)", "o(", "vec"))


@dataclass(frozen=True)
class OcrBlock:
    text: str
    bbox: tuple[float, float, float, float]
    confidence: float
    page_no: int = 1
    latex: str | None = None
    vlm_candidate: str | None = None
    ocr_raw_text: str | None = None
    needs_review: bool = False
    review_reason: str | None = None
    vlm_edit_ratio: float | None = None


@dataclass
class OcrResult:
    provider: str
    blocks: list[OcrBlock] = field(default_factory=list)
    layout: str = "single_column"


def route_confidence(confidence: float) -> str:
    if confidence >= ACCEPT_THRESHOLD:
        return "accept"
    if confidence >= REVIEW_THRESHOLD:
        return "review"
    return "vlm"


def select_vlm_candidates(
    blocks: list[OcrBlock],
    per_page_limit: int = VLM_MAX_PER_PAGE,
    per_task_limit: int = VLM_MAX_PER_TASK,
    formula_enhance: bool = False,
) -> list[OcrBlock]:
    """挑选需要 VLM 复核的候选块：默认仅选低置信 (<0.70)；开启 formula_enhance 时增选含公式特征的中置信块 (<0.90)，严格守住每页 3 块/整卷 5 块上限。"""
    candidates = [
        b
        for b in blocks
        if route_confidence(b.confidence) == "vlm"
        or (formula_enhance and b.confidence < FORMULA_ENHANCE_THRESHOLD and has_formula_hint(b.text))
    ]
    per_page: dict[int, list[OcrBlock]] = {}
    for block in candidates:
        per_page.setdefault(block.page_no, []).append(block)

    def _priority(b: OcrBlock) -> tuple[int, float]:
        # 严格优先保障真正低置信 (<0.70) 块，其次再精修含公式中置信块
        return (0 if route_confidence(b.confidence) == "vlm" else 1, b.confidence)

    selected: list[OcrBlock] = []
    for page_blocks in per_page.values():
        selected.extend(sorted(page_blocks, key=_priority)[:per_page_limit])
    selected.sort(key=_priority)
    return selected[:per_task_limit]


def _bbox_from_item(item: dict) -> tuple[float, float, float, float]:
    location = item.get("location")
    if not isinstance(location, dict) and isinstance(item.get("words"), dict):
        location = item["words"].get("words_location")
    if isinstance(location, dict):
        left = float(location.get("left", 0))
        top = float(location.get("top", 0))
        width = float(location.get("width", 0))
        height = float(location.get("height", 0))
        return left, top, left + width, top + height
    box = item.get("box")
    if isinstance(box, list) and box:
        xs = [float(point[0]) for point in box]
        ys = [float(point[1]) for point in box]
        return min(xs), min(ys), max(xs), max(ys)
    return 0.0, 0.0, 0.0, 0.0


def _text_from_item(item: dict) -> str:
    words_val = item.get("words")
    if isinstance(words_val, dict):
        word = words_val.get("word")
        if isinstance(word, str) and word:
            return word
    for key in ("words", "text", "stem", "content"):
        value = item.get(key)
        if isinstance(value, str) and value:
            return value
    question = item.get("question")
    if isinstance(question, dict):
        for key in ("stem", "content", "text"):
            value = question.get(key)
            if isinstance(value, str) and value:
                return value
    return ""


def _confidence_from_item(item: dict, default: float = 0.9) -> float:
    probability = item.get("probability")
    if isinstance(probability, dict) and probability.get("average") is not None:
        try:
            return float(probability["average"])
        except (TypeError, ValueError):
            return default
    for key in ("score", "confidence"):
        val = item.get(key)
        if val is not None:
            try:
                return float(val)
            except (TypeError, ValueError):
                return default
    return default


def _parse_items(payload: dict, provider: str) -> OcrResult:
    items = payload.get("words_result") or payload.get("results") or payload.get("data") or []
    blocks: list[OcrBlock] = []
    for item in items:
        if not isinstance(item, dict):
            continue
        text = _text_from_item(item)
        if not text:
            continue
        blocks.append(
            OcrBlock(
                text=text,
                bbox=_bbox_from_item(item),
                confidence=_confidence_from_item(item),
                page_no=int(item.get("page_no", 1)),
                latex=item.get("latex"),
            )
        )
    return OcrResult(provider=provider, blocks=blocks, layout=str(payload.get("layout", "single_column")))


def parse_baidu_paper(payload: dict) -> OcrResult:
    return _parse_items(payload, "baidu_paper")


def parse_baidu_general(payload: dict) -> OcrResult:
    return _parse_items(payload, "baidu_general")


def parse_umi_ocr(payload: dict) -> OcrResult:
    return _parse_items(payload, "umi_ocr")


class PaperParserAdapter(Protocol):
    name: str

    def parse(self, image_path: str) -> OcrResult:
        ...


class MockDemoAdapter:
    """无外部密钥时的演示适配器：返回固定三题，覆盖高/中/低置信。"""

    name = "mock_demo"

    def __init__(self, blocks: list[OcrBlock] | None = None) -> None:
        self._blocks = blocks or [
            OcrBlock("1. 已知函数 f(x)=x^2-4x+3，求单调递减区间。", (80, 120, 900, 180), 0.95),
            OcrBlock("2. 求函数 g(x)=sin x 在 [0, 2π] 上的最大值。", (80, 320, 900, 380), 0.81),
            OcrBlock("3. 解方程 log2(x-1)=3。", (80, 520, 900, 580), 0.58),
        ]

    def parse(self, image_path: str) -> OcrResult:
        return OcrResult(provider=self.name, blocks=list(self._blocks))


class HttpAdapter:
    """真实供应商适配器：把 HTTP 调用注入进来，便于测试与替换。

    fallback 非空时，远程识别失败会回退到该适配器（仅 auto 模式启用）。
    """

    def __init__(self, name: str, request: Callable[[str], dict],
                 fallback: "PaperParserAdapter | None" = None) -> None:
        self.name = name
        self._request = request
        self._fallback = fallback

    def parse(self, image_path: str | np.ndarray) -> OcrResult:
        try:
            payload = self._request(image_path)
        except Exception as exc:
            # auto 模式下远程 OCR 不可用（服务没起 / DNS 解析失败 / 超时）时回退本地引擎，
            # 避免整张试卷的解析任务直接 FAILED。
            if self._fallback is None:
                raise
            logger.warning("%s 识别失败（%s），回退本地 OCR 引擎", self.name, exc)
            if isinstance(image_path, np.ndarray) and hasattr(self._fallback, "parse_image"):
                return self._fallback.parse_image(image_path, page_no=1)
            return self._fallback.parse(image_path)
        if self.name == "baidu_paper":
            return parse_baidu_paper(payload)
        if self.name == "baidu_general":
            return parse_baidu_general(payload)
        if self.name == "umi_ocr":
            return parse_umi_ocr(payload)
        raise ValueError(f"unsupported provider: {self.name}")

    def parse_image(self, image: np.ndarray, page_no: int = 1) -> OcrResult:
        result = self.parse(image)
        if page_no != 1:
            result.blocks = [replace(block, page_no=page_no) for block in result.blocks]
        return result


_RAPID_OCR_LOCK = threading.Lock()
_RAPID_INFER_LOCK = threading.Lock()
_RAPID_OCR_ENGINE: Any = None


def _get_rapidocr_engine() -> Any:
    global _RAPID_OCR_ENGINE
    if _RAPID_OCR_ENGINE is None:
        with _RAPID_OCR_LOCK:
            if _RAPID_OCR_ENGINE is None:
                from rapidocr_onnxruntime import RapidOCR

                _RAPID_OCR_ENGINE = RapidOCR()
    return _RAPID_OCR_ENGINE


def is_rapidocr_available() -> bool:
    try:
        import rapidocr_onnxruntime  # noqa: F401
        return True
    except Exception:
        return False


def parse_rapidocr_raw(raw_items: list | None, page_no: int = 1) -> OcrResult:
    """把 RapidOCR 返回的 [[4点坐标, 文本, 置信度], ...] 转为统一 OcrResult。"""
    blocks: list[OcrBlock] = []
    for item in raw_items or []:
        if not isinstance(item, (list, tuple)) or len(item) < 3:
            continue
        box, text, score = item[0], str(item[1]).strip(), float(item[2])
        if not text or not box:
            continue
        xs = [float(pt[0]) for pt in box]
        ys = [float(pt[1]) for pt in box]
        blocks.append(
            OcrBlock(
                text=text,
                bbox=(min(xs), min(ys), max(xs), max(ys)),
                confidence=round(max(0.0, min(1.0, score)), 4),
                page_no=page_no,
            )
        )
    return OcrResult(provider="rapidocr", blocks=blocks)


# 手机原图常见 3000–4000px 长边，直接整张送 OCR 会让 onnxruntime 打满多核且显著变慢。
# 长边超过阈值先等比缩小，识别后把 bbox 按比例换算回原图坐标；
# 题号找回走的是原图左上窄条放大，不经过这里的缩幅，因此小字号题号不受影响。
OCR_MAX_SIDE = int(os.environ.get("OCR_MAX_SIDE", "2400"))


def limit_long_side(image: np.ndarray, max_side: int | None = None) -> tuple[np.ndarray, float]:
    """按长边上限等比缩放，返回 (图像, 缩放系数)；未超限时系数为 1.0。"""
    limit = OCR_MAX_SIDE if max_side is None else max_side
    if limit <= 0:
        return image, 1.0
    height, width = image.shape[:2]
    long_side = max(height, width)
    if long_side <= limit:
        return image, 1.0
    scale = limit / float(long_side)
    resized = cv2.resize(
        image,
        (max(1, int(round(width * scale))), max(1, int(round(height * scale)))),
        interpolation=cv2.INTER_AREA,
    )
    return resized, scale


def restore_boxes(result: OcrResult, scale: float) -> OcrResult:
    """把缩幅后识别出的 bbox 还原回原图坐标（OcrBlock 为 frozen dataclass，需重建）。"""
    if scale == 1.0:
        return result
    inverse = 1.0 / scale
    restored: list[OcrBlock] = []
    for block in result.blocks:
        x1, y1, x2, y2 = block.bbox
        restored.append(
            replace(
                block,
                bbox=(
                    round(x1 * inverse, 2),
                    round(y1 * inverse, 2),
                    round(x2 * inverse, 2),
                    round(y2 * inverse, 2),
                ),
            )
        )
    result.blocks = restored
    return result


class RapidOcrAdapter:
    """本地离线 RapidOCR（Apache-2.0 / PP-OCRv4 ONNX），零 API 费、断网可用。"""

    name = "rapidocr"

    def __init__(self, engine_factory: Callable[[], Any] | None = None) -> None:
        self._engine_factory = engine_factory or _get_rapidocr_engine

    def parse(self, image_path: str) -> OcrResult:
        path = Path(image_path)
        if not path.exists():
            return OcrResult(provider=self.name, blocks=[])
        data = np.fromfile(str(path), dtype=np.uint8)
        image = cv2.imdecode(data, cv2.IMREAD_COLOR)
        if image is None:
            return OcrResult(provider=self.name, blocks=[])
        return self.parse_image(image, page_no=1)

    def parse_image(self, image: np.ndarray, page_no: int = 1) -> OcrResult:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            return OcrResult(provider=self.name, blocks=[])
        engine = self._engine_factory()
        capped, scale = limit_long_side(image)
        with _RAPID_INFER_LOCK:
            raw_items, _ = engine(capped)
        return restore_boxes(parse_rapidocr_raw(raw_items, page_no=page_no), scale)


_PADDLE_OCR_LOCK = threading.Lock()
_PADDLE_INFER_LOCK = threading.Lock()
_PADDLE_OCR_ENGINE: Any = None
_PADDLE_OCR_KEY: tuple[str, ...] = ("", "", "")


def _build_paddleocr_engine(
    lang: str,
    device: str,
    version: str,
    det_model: str = "",
    rec_model: str = "",
    enable_mkldnn: bool = False,
) -> Any:
    from paddleocr import PaddleOCR

    base: dict[str, Any] = {
        "use_doc_orientation_classify": False,
        "use_doc_unwarping": False,
        "use_textline_orientation": False,
        # Windows + PP-OCRv5 在 oneDNN 下会触发 PIR 属性转换崩溃，默认关掉最稳
        "enable_mkldnn": enable_mkldnn,
    }
    if det_model and rec_model:
        base["text_detection_model_name"] = det_model
        base["text_recognition_model_name"] = rec_model
    else:
        base["lang"] = lang
        if version:
            base["ocr_version"] = version

    kwargs = dict(base)
    if device:
        kwargs["device"] = device
    try:
        return PaddleOCR(**kwargs)
    except (TypeError, ValueError) as exc:
        logger.debug("PaddleOCR 高级参数不可用，继续降级: %s", exc)
    try:
        # 3.x 早期版本可能不认识 device
        return PaddleOCR(**base)
    except (TypeError, ValueError) as exc:
        # 2.x 不认识文档方向、enable_mkldnn 与模型名参数
        logger.warning("PaddleOCR 版本较旧，退回 lang=%s 默认模型: %s", lang, exc)
        return PaddleOCR(lang=lang)


def _get_paddleocr_engine(
    lang: str = "ch",
    device: str = "cpu",
    version: str = "PP-OCRv5",
    det_model: str = "PP-OCRv5_mobile_det",
    rec_model: str = "PP-OCRv5_mobile_rec",
    enable_mkldnn: bool = False,
) -> Any:
    global _PADDLE_OCR_ENGINE, _PADDLE_OCR_KEY
    key = (lang, device, version, det_model, rec_model, str(enable_mkldnn))
    if _PADDLE_OCR_ENGINE is None or _PADDLE_OCR_KEY != key:
        with _PADDLE_OCR_LOCK:
            if _PADDLE_OCR_ENGINE is None or _PADDLE_OCR_KEY != key:
                _PADDLE_OCR_ENGINE = _build_paddleocr_engine(
                    lang, device, version, det_model, rec_model, enable_mkldnn)
                _PADDLE_OCR_KEY = key
    return _PADDLE_OCR_ENGINE


@lru_cache(maxsize=1)
def is_paddleocr_available() -> bool:
    """PaddleOCR 与推理后端都装好才算可用，避免只装了壳却无法建引擎。"""
    try:
        import paddle  # noqa: F401
        import paddleocr  # noqa: F401
        return True
    except Exception:
        return False


def _as_list(value: Any) -> list:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return list(value)
    if hasattr(value, "tolist"):
        converted = value.tolist()
        return converted if isinstance(converted, list) else [converted]
    return []


def _paddle_box(poly: Any) -> tuple[float, float, float, float]:
    points = _as_list(poly)
    if not points:
        return 0.0, 0.0, 0.0, 0.0
    if isinstance(points[0], (int, float)) and len(points) >= 4:
        x1, y1, x2, y2 = (float(v) for v in points[:4])
        return min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2)
    xs: list[float] = []
    ys: list[float] = []
    for point in points:
        pair = _as_list(point)
        if len(pair) >= 2:
            xs.append(float(pair[0]))
            ys.append(float(pair[1]))
    if not xs:
        return 0.0, 0.0, 0.0, 0.0
    return min(xs), min(ys), max(xs), max(ys)


def _paddle_res_blocks(res: dict, page_no: int) -> list[OcrBlock]:
    texts = _as_list(res.get("rec_texts"))
    scores = _as_list(res.get("rec_scores"))
    polys = _as_list(res.get("rec_polys")) or _as_list(res.get("rec_boxes")) or _as_list(res.get("dt_polys"))
    blocks: list[OcrBlock] = []
    for index, raw_text in enumerate(texts):
        text = str(raw_text).strip()
        if not text:
            continue
        score = float(scores[index]) if index < len(scores) else 0.9
        bbox = _paddle_box(polys[index]) if index < len(polys) else (0.0, 0.0, 0.0, 0.0)
        blocks.append(
            OcrBlock(
                text=text,
                bbox=bbox,
                confidence=round(max(0.0, min(1.0, score)), 4),
                page_no=page_no,
            )
        )
    return blocks


def _looks_like_legacy_page(node: list | tuple) -> bool:
    for entry in node:
        if (
            isinstance(entry, (list, tuple))
            and len(entry) >= 2
            and isinstance(entry[1], (list, tuple))
            and len(entry[1]) >= 2
            and isinstance(entry[1][0], str)
        ):
            return True
    return False


def parse_paddleocr_result(raw: Any, page_no: int = 1) -> OcrResult:
    """兼容 PaddleOCR 3.x（predict 结果对象）与 2.x（ocr 嵌套列表）两种输出。"""
    blocks: list[OcrBlock] = []

    def walk(node: Any) -> None:
        if node is None:
            return
        payload = getattr(node, "json", None)
        if isinstance(payload, dict):
            res = payload.get("res")
            blocks.extend(_paddle_res_blocks(res if isinstance(res, dict) else payload, page_no))
            return
        if isinstance(node, dict):
            res = node.get("res")
            if isinstance(res, dict) and "rec_texts" in res:
                blocks.extend(_paddle_res_blocks(res, page_no))
            elif "rec_texts" in node:
                blocks.extend(_paddle_res_blocks(node, page_no))
            return
        if isinstance(node, (list, tuple)):
            if _looks_like_legacy_page(node):
                for entry in node:
                    if not (isinstance(entry, (list, tuple)) and len(entry) >= 2):
                        continue
                    pair = entry[1]
                    if not (isinstance(pair, (list, tuple)) and len(pair) >= 2):
                        continue
                    text = str(pair[0]).strip()
                    if not text:
                        continue
                    blocks.append(
                        OcrBlock(
                            text=text,
                            bbox=_paddle_box(entry[0]),
                            confidence=round(max(0.0, min(1.0, float(pair[1]))), 4),
                            page_no=page_no,
                        )
                    )
                return
            for child in node:
                walk(child)

    if raw is not None and not isinstance(raw, (dict, list, tuple)):
        try:
            raw = list(raw)
        except TypeError:
            pass
    walk(raw)
    return OcrResult(provider="paddleocr", blocks=blocks)


class PaddleOcrAdapter:
    """本地 PaddleOCR（Apache-2.0，默认 PP-OCRv5）：中文试卷、复杂版式与竖排场景覆盖更广。"""

    name = "paddleocr"

    def __init__(self, engine_factory: Callable[[], Any] | None = None) -> None:
        self._engine_factory = engine_factory or (lambda: _get_paddleocr_engine())

    def parse(self, image_path: str) -> OcrResult:
        path = Path(image_path)
        if not path.exists():
            return OcrResult(provider=self.name, blocks=[])
        data = np.fromfile(str(path), dtype=np.uint8)
        image = cv2.imdecode(data, cv2.IMREAD_COLOR)
        if image is None:
            return OcrResult(provider=self.name, blocks=[])
        return self.parse_image(image, page_no=1)

    def parse_image(self, image: np.ndarray, page_no: int = 1) -> OcrResult:
        if image is None or not isinstance(image, np.ndarray) or image.size == 0:
            return OcrResult(provider=self.name, blocks=[])
        if image.ndim == 2:
            image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
        elif image.ndim == 3 and image.shape[2] == 1:
            image = cv2.cvtColor(image[:, :, 0], cv2.COLOR_GRAY2BGR)
        engine = self._engine_factory()
        capped, scale = limit_long_side(image)
        rgb = cv2.cvtColor(capped, cv2.COLOR_BGR2RGB)
        with _PADDLE_INFER_LOCK:
            result = parse_paddleocr_result(self._run(engine, rgb), page_no=page_no)
            if not result.blocks:
                fallback = parse_paddleocr_result(self._run(engine, capped), page_no=page_no)
                if fallback.blocks:
                    result = fallback
        return restore_boxes(result, scale)

    @staticmethod
    def _run(engine: Any, image: np.ndarray) -> Any:
        if hasattr(engine, "predict"):
            try:
                return engine.predict(input=image)
            except TypeError:
                return engine.predict(image)
        return engine.ocr(image, cls=True)


def _read_image_b64(image_or_path: str | np.ndarray) -> str:
    if isinstance(image_or_path, np.ndarray):
        ok, buf = cv2.imencode(".png", image_or_path)
        if not ok:
            raise ValueError("failed to encode image array to PNG")
        return base64.b64encode(buf.tobytes()).decode("ascii")
    raw_bytes = Path(image_or_path).read_bytes()
    return base64.b64encode(raw_bytes).decode("ascii")


def make_baidu_requester(
    provider: str,
    api_key: str,
    secret_key: str,
    timeout: float = 10.0,
    transport: httpx.BaseTransport | None = None,
) -> Callable[[str], dict]:
    """构建百度智能云 OCR（试卷分析 / 通用高精度）HTTP 请求器，带 token 内存缓存。"""
    endpoint = (
        "https://aip.baidubce.com/rest/2.0/ocr/v1/doc_analysis"
        if provider == "baidu_paper"
        else "https://aip.baidubce.com/rest/2.0/ocr/v1/accurate"
    )
    token_state: dict[str, Any] = {"token": "", "expires_at": 0.0}
    lock = threading.Lock()

    def _get_token(client: httpx.Client) -> str:
        now = time.time()
        with lock:
            if token_state["token"] and now < token_state["expires_at"] - 60:
                return token_state["token"]
            resp = client.post(
                "https://aip.baidubce.com/oauth/2.0/token",
                params={
                    "grant_type": "client_credentials",
                    "client_id": api_key,
                    "client_secret": secret_key,
                },
            )
            resp.raise_for_status()
            body = resp.json()
            token = body.get("access_token", "")
            if not token:
                raise RuntimeError(f"baidu oauth failed: {body}")
            token_state["token"] = token
            token_state["expires_at"] = now + float(body.get("expires_in", 3600))
            return token

    def _request(image_path: str) -> dict:
        img_b64 = _read_image_b64(image_path)
        client_kwargs: dict[str, Any] = {"timeout": timeout, "trust_env": False}
        if transport is not None:
            client_kwargs["transport"] = transport
        with httpx.Client(**client_kwargs) as client:
            for attempt in range(2):
                token = _get_token(client)
                resp = client.post(
                    endpoint,
                    params={"access_token": token},
                    data={"image": img_b64, "probability": "true"},
                )
                resp.raise_for_status()
                body = resp.json()
                err_code = body.get("error_code")
                if not err_code:
                    return body
                if err_code in (110, 111) and attempt == 0:
                    with lock:
                        token_state["token"] = ""
                        token_state["expires_at"] = 0.0
                    continue
                raise RuntimeError(f"baidu ocr error {err_code}: {body.get('error_msg', '')}")
        raise RuntimeError("baidu ocr failed")

    return _request


def make_umi_ocr_requester(
    base_url: str,
    timeout: float = 10.0,
    transport: httpx.BaseTransport | None = None,
) -> Callable[[str], dict]:
    """构建本地 Umi-OCR HTTP 请求器。"""
    url = f"{base_url.rstrip('/')}/api/ocr"

    def _request(image_path: str) -> dict:
        img_b64 = _read_image_b64(image_path)
        client_kwargs: dict[str, Any] = {"timeout": timeout, "trust_env": False}
        if transport is not None:
            client_kwargs["transport"] = transport
        with httpx.Client(**client_kwargs) as client:
            resp = client.post(url, json={"base64": img_b64, "options": {"data.format": "dict"}})
            resp.raise_for_status()
            body = resp.json()
            code = body.get("code")
            if code not in (None, 100, 101):
                raise RuntimeError(f"umi_ocr error {code}: {body.get('data', '')}")
            return body

    return _request


PROVIDERS = ("paddleocr", "rapidocr", "baidu_paper", "baidu_general", "umi_ocr", "mock_demo", "auto")


def _local_adapter(
    lang: str = "ch",
    device: str = "cpu",
    version: str = "PP-OCRv5",
    det_model: str = "PP-OCRv5_mobile_det",
    rec_model: str = "PP-OCRv5_mobile_rec",
    enable_mkldnn: bool = False,
) -> PaperParserAdapter:
    """本地引擎优先 PaddleOCR（PP-OCRv5），未安装则退回 RapidOCR。"""
    if is_paddleocr_available():
        return PaddleOcrAdapter(lambda: _get_paddleocr_engine(
            lang, device, version, det_model, rec_model, enable_mkldnn))
    if is_rapidocr_available():
        return RapidOcrAdapter()
    raise RuntimeError("没有可用的真实 OCR 引擎，请安装 PaddleOCR 或 RapidOCR；演示请显式设置 mock_demo")


def get_adapter(name: str, request: Callable[[str], dict] | None = None) -> PaperParserAdapter:
    if name == "mock_demo":
        return MockDemoAdapter()
    if name == "rapidocr":
        return RapidOcrAdapter()
    if name == "paddleocr":
        return PaddleOcrAdapter()
    if name in {"baidu_paper", "baidu_general", "umi_ocr"}:
        if request is None:
            raise ValueError(f"provider {name} requires a request callable")
        return HttpAdapter(name, request)
    raise ValueError(f"unknown provider: {name}")


def _umi_ocr_reachable(base_url: str, timeout: float = 2.0) -> bool:
    """探测 Umi-OCR 服务是否可达。

    只做一次 HTTP 握手，不发送识别请求；拿到任何 HTTP 响应即视为服务在跑
    （404 / 405 说明端口通，只是路径不对），连接或 DNS 失败则视为不可达。
    """
    if not base_url:
        return False
    try:
        with httpx.Client(timeout=timeout, trust_env=False) as client:
            client.get(f"{base_url.rstrip('/')}/health")
            return True
    except httpx.HTTPError:
        return False
    except Exception:
        return False


def build_configured_adapter(
    provider: str = "auto",
    *,
    baidu_api_key: str = "",
    baidu_secret_key: str = "",
    umi_base_url: str = "",
    timeout: float = 10.0,
    paddleocr_lang: str = "ch",
    paddleocr_device: str = "cpu",
    paddleocr_version: str = "PP-OCRv5",
    paddleocr_det_model: str = "PP-OCRv5_mobile_det",
    paddleocr_rec_model: str = "PP-OCRv5_mobile_rec",
    paddleocr_enable_mkldnn: bool = False,
) -> PaperParserAdapter:
    """真实 OCR 仅在真实引擎间回退；演示数据必须显式选择。"""
    name = (provider or "auto").strip().lower()
    if name == "mock":
        name = "mock_demo"
    if name not in PROVIDERS:
        raise ValueError(f"unknown OCR provider: {name}")

    def local() -> PaperParserAdapter:
        return _local_adapter(
            paddleocr_lang, paddleocr_device, paddleocr_version,
            paddleocr_det_model, paddleocr_rec_model, paddleocr_enable_mkldnn,
        )

    def optional_local() -> PaperParserAdapter | None:
        try:
            return local()
        except RuntimeError:
            # 云端仍可独立使用；本地引擎缺失时云端故障应显式报错。
            return None

    auto_mode = name == "auto"
    if auto_mode:
        # 真实引擎降级链：百度云 → Umi-OCR → 本地 PaddleOCR → RapidOCR。
        # 每一级都要先确认「真的可用」再选中——配置存在不等于服务在跑：
        # 仓库根 .env 的 UMI_OCR_BASE_URL 指向 Docker 内的 umi-ocr 主机名，
        # 本机直跑时该主机名无法解析，若照配置直接选中会让整单解析任务 FAILED。
        if baidu_api_key and baidu_secret_key:
            name = "baidu_paper"
        elif umi_base_url and _umi_ocr_reachable(umi_base_url):
            name = "umi_ocr"
        elif umi_base_url:
            logger.warning("Umi-OCR %s 不可达，auto 自动回退本地 OCR 引擎", umi_base_url)
            return local()
        else:
            return local()

    if name == "paddleocr":
        if is_paddleocr_available():
            return PaddleOcrAdapter(lambda: _get_paddleocr_engine(
                paddleocr_lang, paddleocr_device, paddleocr_version,
                paddleocr_det_model, paddleocr_rec_model, paddleocr_enable_mkldnn))
        logger.warning("paddleocr / paddlepaddle 未安装，回退本地可用引擎")
        return local()

    if name == "rapidocr":
        if is_rapidocr_available():
            return RapidOcrAdapter()
        logger.warning("rapidocr-onnxruntime 未安装，自动降级至本地可用引擎")
        return local()

    if name in {"baidu_paper", "baidu_general"}:
        if baidu_api_key and baidu_secret_key:
            requester = make_baidu_requester(name, baidu_api_key, baidu_secret_key, timeout=timeout)
            return HttpAdapter(name, requester, fallback=optional_local() if auto_mode else None)
        logger.warning("%s 未配置 BAIDU_OCR_API_KEY / SECRET_KEY，回退本地可用引擎", name)
        return local()

    if name == "umi_ocr":
        if umi_base_url:
            requester = make_umi_ocr_requester(umi_base_url, timeout=timeout)
            return HttpAdapter(name, requester, fallback=optional_local() if auto_mode else None)
        logger.warning("umi_ocr 未配置 UMI_OCR_BASE_URL，回退本地可用引擎")
        return local()

    return MockDemoAdapter()


# ---------- 自定义训练扩展点（用户自行 fine-tune 后挂入） ----------

# Pix2Tex 公式引擎：pip install pix2tex 后自动可用，OcrBlock.latex 被填充
def is_formula_only(text: str, max_chars: int = 24) -> bool:
    """判断是否为「纯公式短片段」：不含中文且长度有限。

    Pix2Tex 只适合处理孤立公式裁剪；中文题干一旦被 LaTeX 顶替，
    题号与题干会整体丢失（实测整卷 4 题 → 0 题）。
    """
    if not text:
        return False
    stripped = text.strip()
    if not stripped or len(stripped) > max_chars:
        return False
    return not any("\u4e00" <= ch <= "\u9fff" for ch in stripped)


def enhance_formula_blocks(image: np.ndarray, blocks: list[OcrBlock]) -> None:
    """对包含数理符号的 OcrBlock 跑 Pix2Tex 填充 block.latex；未安装时空操作。"""


try:  # pragma: no cover - Pix2Tex 可选依赖，未装时空操作，覆盖在空函数分支
    from pix2tex.cli import LatexOCR as _Pix2TexLatexOCR
    _pix2tex_instance: Any | None = None

    def _get_pix2tex() -> Any | None:
        global _pix2tex_instance
        if _pix2tex_instance is None:
            try:
                _pix2tex_instance = _Pix2TexLatexOCR()
                logger.info("Pix2Tex 公式引擎加载成功")
            except Exception as exc:
                logger.warning("Pix2Tex 加载失败：%s", exc)
        return _pix2tex_instance

    def enhance_formula_blocks(image: np.ndarray, blocks: list[OcrBlock]) -> None:  # noqa: F811
        # Pix2Tex 每次都要过一遍视觉模型（CPU 上单块数秒），默认关闭；
        # 需要 LaTeX 精修时显式设置 PIX2TEX_ENABLED=1。
        if os.environ.get("PIX2TEX_ENABLED", "0") != "1":
            return
        enhancer = _get_pix2tex()
        if enhancer is None:
            return
        h, w = image.shape[:2]
        for index, block in enumerate(blocks):
            if block.latex or not has_formula_hint(block.text) or not is_formula_only(block.text):
                continue
            x1, y1, x2, y2 = [int(max(0, min(v, w if i % 2 == 0 else h))) for i, v in enumerate(block.bbox)]
            if x2 - x1 < 10 or y2 - y1 < 5:
                continue
            crop = image[y1:y2, x1:x2]
            if crop.size == 0:
                continue
            try:
                from PIL import Image as _PILImage
                pil_crop = _PILImage.fromarray(cv2.cvtColor(crop, cv2.COLOR_BGR2RGB))
                latex = enhancer(pil_crop)
                if latex:
                    # OcrBlock 是 frozen dataclass，必须用 replace 生成新对象并回写列表
                    blocks[index] = replace(block, latex=str(latex).strip())
            except Exception as exc:
                logger.debug("Pix2Tex 公式识别失败：%s", exc)
except ImportError:
    pass


def paddleocr_rec_model_override() -> str | None:
    """返回自定义 fine-tune 的 rec 模型路径，或 None 用 PaddleOCR 默认。

    扩展点：用 PPOCRLabel 标注手写体数据 + PaddleOCR tools/train.py fine-tune 后，
    把 rec.pdparams 放到 data/.custom_models/ 并设 env CUSTOM_HTR_REC=1 即自动替换。
    """
    custom = Path(__file__).resolve().parents[2] / "data/.custom_models/rec.pdparams"
    if custom.exists() and os.environ.get("CUSTOM_HTR_REC", "") == "1":
        logger.info("使用自定义 fine-tune 的手写体识别模型：%s", custom)
        return str(custom)
    return None
