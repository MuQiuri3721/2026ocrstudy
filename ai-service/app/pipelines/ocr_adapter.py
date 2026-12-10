from __future__ import annotations

import base64
import logging
import threading
import time
from dataclasses import dataclass, field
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


def has_formula_hint(text: str) -> bool:
    """启发式判断文本块是否包含数理公式特征符号（触发低成本 qwen-vl-ocr 精修 LaTeX）。"""
    if not text:
        return False
    if any(ch in _FORMULA_HINT_CHARS for ch in text):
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
    if isinstance(probability, dict) and "average" in probability:
        return float(probability["average"])
    for key in ("score", "confidence"):
        if key in item:
            return float(item[key])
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
    """真实供应商适配器：把 HTTP 调用注入进来，便于测试与替换。"""

    def __init__(self, name: str, request: Callable[[str], dict]) -> None:
        self.name = name
        self._request = request

    def parse(self, image_path: str) -> OcrResult:
        payload = self._request(image_path)
        if self.name == "baidu_paper":
            return parse_baidu_paper(payload)
        if self.name == "baidu_general":
            return parse_baidu_general(payload)
        if self.name == "umi_ocr":
            return parse_umi_ocr(payload)
        raise ValueError(f"unsupported provider: {self.name}")


_RAPID_OCR_LOCK = threading.Lock()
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
        engine = self._engine_factory()
        raw_items, _ = engine(image)
        return parse_rapidocr_raw(raw_items, page_no=page_no)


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
        client_kwargs: dict[str, Any] = {"timeout": timeout}
        if transport is not None:
            client_kwargs["transport"] = transport
        with httpx.Client(**client_kwargs) as client:
            token = _get_token(client)
            resp = client.post(
                endpoint,
                params={"access_token": token},
                data={"image": img_b64, "probability": "true"},
            )
            resp.raise_for_status()
            return resp.json()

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
        client_kwargs: dict[str, Any] = {"timeout": timeout}
        if transport is not None:
            client_kwargs["transport"] = transport
        with httpx.Client(**client_kwargs) as client:
            resp = client.post(url, json={"base64": img_b64, "options": {"data.format": "dict"}})
            resp.raise_for_status()
            return resp.json()

    return _request


PROVIDERS = ("rapidocr", "baidu_paper", "baidu_general", "umi_ocr", "mock_demo", "auto")


def get_adapter(name: str, request: Callable[[str], dict] | None = None) -> PaperParserAdapter:
    if name == "mock_demo":
        return MockDemoAdapter()
    if name == "rapidocr":
        return RapidOcrAdapter()
    if name in {"baidu_paper", "baidu_general", "umi_ocr"}:
        if request is None:
            raise ValueError(f"provider {name} requires a request callable")
        return HttpAdapter(name, request)
    raise ValueError(f"unknown provider: {name}")


def build_configured_adapter(
    provider: str = "mock_demo",
    *,
    baidu_api_key: str = "",
    baidu_secret_key: str = "",
    umi_base_url: str = "",
    timeout: float = 10.0,
) -> PaperParserAdapter:
    """按运行期环境变量构建真实 OCR 适配器，缺少密钥时优雅回退。"""
    name = (provider or "mock_demo").strip().lower()
    if name == "mock":
        name = "mock_demo"

    if name == "auto":
        if baidu_api_key and baidu_secret_key:
            name = "baidu_paper"
        elif umi_base_url:
            name = "umi_ocr"
        elif is_rapidocr_available():
            name = "rapidocr"
        else:
            name = "mock_demo"

    if name == "rapidocr":
        if is_rapidocr_available():
            return RapidOcrAdapter()
        logger.warning("rapidocr-onnxruntime 未安装，自动降级至 mock_demo")
        return MockDemoAdapter()

    if name in {"baidu_paper", "baidu_general"}:
        if baidu_api_key and baidu_secret_key:
            return HttpAdapter(name, make_baidu_requester(name, baidu_api_key, baidu_secret_key, timeout=timeout))
        logger.warning("%s 未配置 BAIDU_OCR_API_KEY / SECRET_KEY，回退本地可用引擎", name)
        return RapidOcrAdapter() if is_rapidocr_available() else MockDemoAdapter()

    if name == "umi_ocr":
        if umi_base_url:
            return HttpAdapter(name, make_umi_ocr_requester(umi_base_url, timeout=timeout))
        logger.warning("umi_ocr 未配置 UMI_OCR_BASE_URL，回退本地可用引擎")
        return RapidOcrAdapter() if is_rapidocr_available() else MockDemoAdapter()

    return MockDemoAdapter()
