"""MinerU 精档解析适配器。

智阅启思的「精档」不是换一个通用大模型，而是接一条**版面分析 + 公式识别 + 表格识别**的
专用流水线（MinerU 2.x pipeline 后端，CPU 可跑）。快档继续走 PaddleOCR / RapidOCR。

设计要点：
- MinerU 装在独立的虚拟环境里（torch 依赖重，不能污染主服务环境），这里以子进程调用，
  进程间只传 PNG 与 JSON，主服务不 import torch。
- 输出取其 ``*_middle.json``：``pdf_info[*].para_blocks[*]`` 带 ``bbox`` 与 ``lines[*].spans[*]``，
  正好能映射成流程里的 ``OcrBlock``（文字 + 四点框 + 置信度）。
- 参考 MinerU 自身的 Markdown 生成逻辑（``pipeline_middle_json_mkcontent.py``）：
  表格块保留 caption / HTML 单元格内容 / footnote；图片块保留题注；公式块保留 LaTeX 定界符，
  行内公式 span 也包上 ``$...$``，避免表格题、图注题在切题时丢失语义。
- 子进程的 HOME/缓存目录必须显式指向可写目录：Windows 上 ultralytics 会往
  ``%APPDATA%\\Ultralytics`` 写 settings.yaml，模型默认落到 ``~/.cache``。
- 同一张页面图（预处理后内容一致）的结果按内容哈希落盘缓存，重跑任务时省掉
  60s 的模型加载；缓存损坏/读写失败时自动忽略，不影响主流程。
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
from html.parser import HTMLParser
from pathlib import Path

import cv2
import numpy as np

from app.pipelines.ocr_adapter import OcrBlock, OcrResult

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[3]
CACHE_VERSION = 1

# 这些 block 类型自带 LaTeX 语义，直接当公式处理
FORMULA_TYPES = {"equation", "interline_equation", "inline_equation"}
# 图片块 / 表格块内部只保留可读文本，跳过纯图片本体
_NON_TEXT_TYPES = {"image_body", "figure_body"}


def _resolve_default_exe() -> Path:
    """按 环境变量 → PATH 中的 mineru → 仓库内约定目录 依次解析可执行文件，避免硬编码某台机器路径。"""
    configured = os.environ.get("MINERU_EXE", "").strip()
    if configured:
        return Path(configured)
    found = shutil.which("mineru")
    if found:
        return Path(found)
    return REPO_ROOT / ".mineru" / "Scripts" / "mineru.exe"


DEFAULT_EXE = _resolve_default_exe()
DEFAULT_CACHE = Path(
    os.environ.get("MINERU_CACHE_DIR", str(REPO_ROOT / "data" / ".cache" / "mineru"))
)
DEFAULT_TIMEOUT = int(os.environ.get("MINERU_TIMEOUT_SEC", "600"))


class _TableTextExtractor(HTMLParser):
    """把 MinerU 表格模型输出的 HTML ``<table>`` 解析成按行 ``|`` 分隔的纯文本。"""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[list[str]] = []
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs) -> None:  # noqa: ANN001 - HTMLParser 接口
        name = tag.lower()
        if name == "tr":
            self._row = []
        elif name in {"td", "th"}:
            if self._row is None:
                self._row = []
            self._cell = []
        elif name == "br" and self._cell is not None:
            self._cell.append(" ")

    def handle_endtag(self, tag: str) -> None:
        name = tag.lower()
        if name in {"td", "th"} and self._cell is not None and self._row is not None:
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif name == "tr" and self._row is not None:
            if any(cell for cell in self._row):
                self.rows.append(self._row)
            self._row = None

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)


def html_table_to_text(html: str | None) -> str:
    """将表格 HTML 转为保留行列关系的文本；解析失败时退化为去标签纯文本。"""
    if not html or not html.strip():
        return ""
    parser = _TableTextExtractor()
    try:
        parser.feed(html)
        parser.close()
    except Exception:  # noqa: BLE001 - 畸形 HTML 不应拖垮整页解析
        parser.rows = []
    rows = parser.rows
    if not rows:
        return " ".join(re.sub(r"<[^>]+>", " ", html).split())
    width = max(len(row) for row in rows)
    normalized = [row + [""] * (width - len(row)) for row in rows]
    return "\n".join(" | ".join(row).strip() for row in normalized)


def _ensure_dollar(value: str, inline: bool) -> str:
    """为裸 LaTeX 内容补上 ``$...$`` / ``$$...$$`` 定界符；已带定界符则原样保留。"""
    text = value.strip()
    if not text or "$" in text:
        return text
    if inline:
        return f"${text}$"
    return f"$${text}$$"


def _is_cjk(ch: str) -> bool:
    return "\u4e00" <= ch <= "\u9fff" or "\u3000" <= ch <= "\u303f" or "\uff00" <= ch <= "\uffef"


def _join_spans(parts: list[str]) -> str:
    """拼接同一行内多个 span：中文/全角标点相邻时不额外插空格，西文之间保留一个空格。"""
    out = ""
    for part in parts:
        if not part:
            continue
        if not out:
            out = part
            continue
        prev = out[-1]
        nxt = part[0]
        if _is_cjk(prev) or _is_cjk(nxt):
            out += part
        else:
            out += " " + part
    return out.strip()


class MineruAdapter:
    """调用 MinerU CLI 解析单页图片，返回 OcrResult。"""

    name = "mineru"

    def __init__(
        self,
        exe: Path | str | None = None,
        cache_dir: Path | str | None = None,
        timeout: int | None = None,
        model_source: str = "modelscope",
        use_cache: bool = True,
    ) -> None:
        resolved_exe = Path(exe) if exe is not None else _resolve_default_exe()
        self.exe = resolved_exe
        self.cache_dir = Path(cache_dir) if cache_dir is not None else DEFAULT_CACHE
        self.timeout = int(timeout) if timeout is not None else DEFAULT_TIMEOUT
        self.model_source = model_source or "modelscope"
        self.use_cache = use_cache

    # -- 能力探测 -------------------------------------------------------
    def available(self) -> bool:
        return self.exe.is_file()

    # -- 对外接口 -------------------------------------------------------
    def parse(self, image_path: str) -> OcrResult:
        path = Path(image_path)
        workdir = self._workdir()
        target = workdir / path.name
        try:
            shutil.copyfile(path, target)
            return self._run(workdir, [target])[0]
        finally:
            shutil.rmtree(workdir, ignore_errors=True)

    def parse_image(self, image: np.ndarray, page_no: int = 1) -> OcrResult:
        """接收内存中的页面图像（预处理后），落盘后交给 MinerU。"""
        workdir = self._workdir()
        target = workdir / f"page_{page_no:03d}.png"
        try:
            ok, encoded = cv2.imencode(".png", image)
            if not ok:
                raise RuntimeError("页面图像编码失败")
            target.write_bytes(encoded.tobytes())
            return self._run(workdir, [target])[0]
        finally:
            shutil.rmtree(workdir, ignore_errors=True)

    def parse_many(self, images: list[np.ndarray]) -> list[OcrResult]:
        """多页一次进一个 MinerU 进程，省掉重复加载模型的开销；命中内容缓存的页面直接复用结果。"""
        if not images:
            return []
        keys = [self._cache_key(image, index + 1) for index, image in enumerate(images)]
        results: list[OcrResult | None] = [
            self._load_cached(key) if self.use_cache else None for key in keys
        ]
        missing = [index for index, result in enumerate(results) if result is None]
        if not missing:
            return [result for result in results if result is not None]

        workdir = self._workdir()
        targets: list[Path] = []
        try:
            for index in missing:
                ok, encoded = cv2.imencode(".png", images[index])
                if not ok:
                    raise RuntimeError("页面图像编码失败")
                target = workdir / f"page_{index + 1:03d}.png"
                target.write_bytes(encoded.tobytes())
                targets.append(target)
            parsed = self._run(workdir, targets)
            for index, result in zip(missing, parsed):
                results[index] = result
                if self.use_cache:
                    self._save_cached(keys[index], result)
        finally:
            shutil.rmtree(workdir, ignore_errors=True)
        return [result for result in results if result is not None]

    # -- 内部实现 -------------------------------------------------------
    def _workdir(self) -> Path:
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        return Path(tempfile.mkdtemp(prefix="mineru-", dir=self.cache_dir))

    def _env(self) -> dict[str, str]:
        env = dict(os.environ)
        env.update(
            {
                "YOLO_CONFIG_DIR": str(self.cache_dir / "ultralytics"),
                "HF_HOME": str(self.cache_dir / "hf"),
                "MODELSCOPE_CACHE": str(self.cache_dir / "modelscope"),
                "MINERU_MODEL_SOURCE": self.model_source or "modelscope",
                "PYTHONIOENCODING": "utf-8",
            }
        )
        for key in ("ultralytics", "hf", "modelscope"):
            (self.cache_dir / key).mkdir(parents=True, exist_ok=True)
        return env

    def _run(self, workdir: Path, targets: list[Path]) -> list[OcrResult]:
        out_dir = workdir / "out"
        cmd = [str(self.exe), "-p", str(workdir), "-o", str(out_dir), "-b", "pipeline"]
        completed = subprocess.run(
            cmd,
            capture_output=True,
            timeout=self.timeout,
            env=self._env(),
            check=False,
        )
        if completed.returncode != 0:
            stderr = (completed.stderr or b"").decode("utf-8", errors="replace")[-800:]
            raise RuntimeError(f"MinerU 解析失败(rc={completed.returncode}): {stderr}")

        results: list[OcrResult] = []
        for target in targets:
            middle = self._find_middle(out_dir, target.stem)
            if middle is None:
                raise RuntimeError(f"MinerU 未产出 middle.json: {target.stem}")
            results.append(self._to_result(middle))
        return results

    @staticmethod
    def _find_middle(out_dir: Path, stem: str) -> Path | None:
        candidates = sorted(out_dir.rglob(f"{stem}_middle.json"))
        return candidates[0] if candidates else None

    # -- middle.json → OcrResult -------------------------------------------------
    def _to_result(self, middle_path: Path) -> OcrResult:
        payload = json.loads(middle_path.read_text(encoding="utf-8"))
        blocks: list[OcrBlock] = []
        for page in payload.get("pdf_info", []):
            page_no = int(page.get("page_idx", 0)) + 1
            for block in page.get("para_blocks", []):
                self._collect_para_block(block, page_no, blocks)
        return OcrResult(provider=self.name, blocks=blocks)

    def _collect_para_block(self, block: dict, page_no: int, out: list[OcrBlock]) -> None:
        type_name = str(block.get("type") or "text").lower()
        nested = block.get("blocks") or []

        if type_name == "table":
            if nested:
                for sub in nested:
                    sub_type = str(sub.get("type") or "").lower()
                    if sub_type in _NON_TEXT_TYPES:
                        continue
                    if sub_type == "table_body":
                        table_text = self._table_body_text(sub)
                        if table_text:
                            bbox = self._bbox(sub.get("bbox") or block.get("bbox"))
                            out.append(
                                OcrBlock(
                                    text=table_text,
                                    bbox=bbox,
                                    confidence=0.92,
                                    page_no=page_no,
                                )
                            )
                    else:
                        self._emit_lines(sub, page_no, out)
            else:
                table_text = self._table_body_text(block)
                if table_text:
                    out.append(
                        OcrBlock(
                            text=table_text,
                            bbox=self._bbox(block.get("bbox")),
                            confidence=0.92,
                            page_no=page_no,
                        )
                    )
            return

        if type_name in {"image", "figure"}:
            if nested:
                for sub in nested:
                    sub_type = str(sub.get("type") or "").lower()
                    if sub_type in _NON_TEXT_TYPES:
                        continue
                    # 题注 / 脚注进入文本流，保证「如图 1 所示」类题目不丢图注语义
                    self._emit_lines(sub, page_no, out)
            return

        # text / title / list / index / equation / caption / footnote 等均按行输出
        self._emit_lines(block, page_no, out)

    def _table_body_text(self, block: dict) -> str:
        html_parts: list[str] = []
        plain_parts: list[str] = []
        direct_html = block.get("html")
        if isinstance(direct_html, str) and direct_html.strip():
            html_parts.append(direct_html)
        for line in block.get("lines", []) or []:
            for span in line.get("spans", []) or []:
                html = span.get("html")
                if isinstance(html, str) and html.strip():
                    html_parts.append(html)
                    continue
                content = str(span.get("content") or "").strip()
                if content:
                    plain_parts.append(content)
        if html_parts:
            converted = [html_table_to_text(part) for part in html_parts]
            return "\n".join(part for part in converted if part).strip()
        return "\n".join(plain_parts).strip()

    def _emit_lines(
        self,
        block: dict,
        page_no: int,
        out: list[OcrBlock],
        default_confidence: float = 0.9,
    ) -> None:
        type_name = str(block.get("type") or "text").lower()
        is_formula_block = type_name in FORMULA_TYPES
        block_bbox = block.get("bbox")
        # 逐行输出：下游的切题（栏检测 + 行距聚类 + 题号正则）按行工作，
        # 段落级合并会把整页正文糊成一块，反而切不开题。
        for line in block.get("lines", []) or []:
            parts: list[str] = []
            confidence = 0.0
            for span in line.get("spans", []) or []:
                span_type = str(span.get("type") or "text").lower()
                content = str(span.get("content") or "").strip()
                if not content:
                    continue
                if span_type in {"inline_equation", "interline_equation", "equation"}:
                    content = _ensure_dollar(content, inline=span_type == "inline_equation")
                elif is_formula_block:
                    content = _ensure_dollar(content, inline=False)
                parts.append(content)
                confidence = max(confidence, float(span.get("score") or 0.0))
            text = _join_spans(parts)
            if not text:
                continue
            bbox = self._bbox(line.get("bbox") or block_bbox)
            out.append(
                OcrBlock(
                    text=text,
                    bbox=bbox,
                    confidence=confidence or default_confidence,
                    page_no=page_no,
                    latex=text if is_formula_block else None,
                )
            )

    @staticmethod
    def _bbox(raw: object) -> tuple[float, float, float, float]:
        if isinstance(raw, (list, tuple)) and len(raw) >= 4:
            try:
                values = [float(v) for v in raw[:4]]
                return (values[0], values[1], values[2], values[3])
            except (TypeError, ValueError):
                pass
        return (0.0, 0.0, 0.0, 0.0)

    # -- 内容缓存 ---------------------------------------------------------
    @staticmethod
    def fingerprint(image: np.ndarray) -> str:
        return hashlib.sha256(image.tobytes()).hexdigest()[:16]

    def _cache_key(self, image: np.ndarray, page_no: int) -> str:
        digest = hashlib.sha256()
        digest.update(f"v{CACHE_VERSION}|p{page_no}|{image.shape}|".encode("utf-8"))
        digest.update(image.tobytes())
        return digest.hexdigest()[:32]

    def _cache_path(self, key: str) -> Path:
        return self.cache_dir / "results" / f"{key}.json"

    def _load_cached(self, key: str) -> OcrResult | None:
        path = self._cache_path(key)
        if not path.exists():
            return None
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            blocks = [
                OcrBlock(
                    text=str(item.get("text") or ""),
                    bbox=tuple(float(v) for v in item.get("bbox", (0, 0, 0, 0))[:4]),
                    confidence=float(item.get("confidence") or 0.9),
                    page_no=int(item.get("page_no") or 1),
                    latex=item.get("latex"),
                    vlm_candidate=item.get("vlm_candidate"),
                    ocr_raw_text=item.get("ocr_raw_text"),
                    needs_review=bool(item.get("needs_review")),
                    review_reason=item.get("review_reason"),
                    vlm_edit_ratio=item.get("vlm_edit_ratio"),
                )
                for item in payload.get("blocks", [])
                if isinstance(item, dict)
            ]
            return OcrResult(
                provider=str(payload.get("provider") or self.name),
                blocks=blocks,
                layout=str(payload.get("layout") or "single_column"),
            )
        except Exception as exc:  # noqa: BLE001 - 缓存损坏时静默回源
            logger.debug("MinerU 缓存读取失败，将重新解析: %s", exc)
            return None

    def _save_cached(self, key: str, result: OcrResult) -> None:
        try:
            path = self._cache_path(key)
            path.parent.mkdir(parents=True, exist_ok=True)
            payload = {
                "provider": result.provider,
                "layout": result.layout,
                "blocks": [
                    {
                        "text": block.text,
                        "bbox": list(block.bbox),
                        "confidence": block.confidence,
                        "page_no": block.page_no,
                        "latex": block.latex,
                        "vlm_candidate": block.vlm_candidate,
                        "ocr_raw_text": block.ocr_raw_text,
                        "needs_review": block.needs_review,
                        "review_reason": block.review_reason,
                        "vlm_edit_ratio": block.vlm_edit_ratio,
                    }
                    for block in result.blocks
                ],
            }
            import tempfile
            tmp_path: Path | None = None
            try:
                with tempfile.NamedTemporaryFile(
                    mode="w", encoding="utf-8", dir=path.parent, suffix=".tmp", delete=False
                ) as tmp_file:
                    tmp_file.write(json.dumps(payload, ensure_ascii=False))
                    tmp_path = Path(tmp_file.name)
                tmp_path.replace(path)
            except Exception:
                if tmp_path is not None:
                    tmp_path.unlink(missing_ok=True)
                raise
        except Exception as exc:  # noqa: BLE001 - 缓存写入失败不影响结果返回
            logger.debug("MinerU 缓存写入失败: %s", exc)
