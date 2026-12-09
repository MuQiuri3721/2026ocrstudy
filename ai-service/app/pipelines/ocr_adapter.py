from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Protocol

ACCEPT_THRESHOLD = 0.92
REVIEW_THRESHOLD = 0.70
VLM_MAX_PER_PAGE = 3
VLM_MAX_PER_TASK = 5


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
) -> list[OcrBlock]:
    """挑选需要 VLM 复核的低置信块：每页最多 3 块、整卷硬上限 5 块。"""
    low = [b for b in blocks if route_confidence(b.confidence) == "vlm"]
    per_page: dict[int, list[OcrBlock]] = {}
    for block in low:
        per_page.setdefault(block.page_no, []).append(block)

    selected: list[OcrBlock] = []
    for page_blocks in per_page.values():
        selected.extend(sorted(page_blocks, key=lambda b: b.confidence)[:per_page_limit])
    selected.sort(key=lambda b: b.confidence)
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


PROVIDERS = ("baidu_paper", "baidu_general", "umi_ocr", "mock_demo")


def get_adapter(name: str, request: Callable[[str], dict] | None = None) -> PaperParserAdapter:
    if name == "mock_demo":
        return MockDemoAdapter()
    if name in {"baidu_paper", "baidu_general", "umi_ocr"}:
        if request is None:
            raise ValueError(f"provider {name} requires a request callable")
        return HttpAdapter(name, request)
    raise ValueError(f"unknown provider: {name}")
