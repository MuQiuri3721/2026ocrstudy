"""MinerU 精档解析适配器。

智阅启思的「精档」不是换一个通用大模型，而是接一条**版面分析 + 公式识别 + 表格识别**的
专用流水线（MinerU 2.x pipeline 后端，CPU 可跑）。快档继续走 RapidOCR。

设计要点：
- MinerU 装在独立的虚拟环境里（torch 依赖重，不能污染主服务环境），这里以子进程调用，
  进程间只传 PNG 与 JSON，主服务不 import torch。
- 输出取其 ``*_middle.json``：``pdf_info[*].para_blocks[*]`` 带 ``bbox`` 与 ``lines[*].spans[*].content``，
  正好能映射成流程里的 ``OcrBlock``（文字 + 四点框 + 置信度）。
- 子进程的 HOME/缓存目录必须显式指向可写目录：Windows 上 ultralytics 会往
  ``%APPDATA%\\Ultralytics`` 写 settings.yaml，模型默认落到 ``~/.cache``。
"""
from __future__ import annotations

import hashlib
import json
import logging
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np

from app.pipelines.ocr_adapter import OcrBlock, OcrResult

logger = logging.getLogger(__name__)

DEFAULT_EXE = Path(
    os.environ.get("MINERU_EXE", r"C:\Users\Cypress\2026ocrstudy\mineru2-venv\Scripts\mineru.exe")
)
REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_CACHE = Path(
    os.environ.get("MINERU_CACHE_DIR", str(REPO_ROOT / "data" / ".cache" / "mineru"))
)
DEFAULT_TIMEOUT = int(os.environ.get("MINERU_TIMEOUT_SEC", "600"))

# 这些 block 类型自带 LaTeX 语义，直接当公式处理
FORMULA_TYPES = {"equation", "interline_equation", "inline_equation"}


class MineruAdapter:
    """调用 MinerU CLI 解析单页图片，返回 OcrResult。"""

    name = "mineru"

    def __init__(
        self,
        exe: Path | str = DEFAULT_EXE,
        cache_dir: Path | str = DEFAULT_CACHE,
        timeout: int = DEFAULT_TIMEOUT,
    ) -> None:
        self.exe = Path(exe)
        self.cache_dir = Path(cache_dir)
        self.timeout = timeout

    # -- 能力探测 -------------------------------------------------------
    def available(self) -> bool:
        return self.exe.exists()

    # -- 对外接口 -------------------------------------------------------
    def parse(self, image_path: str) -> OcrResult:
        path = Path(image_path)
        workdir = self._workdir()
        target = workdir / path.name
        shutil.copyfile(path, target)
        try:
            return self._run(workdir, [target])[0]
        finally:
            shutil.rmtree(workdir, ignore_errors=True)

    def parse_image(self, image: np.ndarray, page_no: int = 1) -> OcrResult:
        """接收内存中的页面图像（预处理后），落盘后交给 MinerU。"""
        workdir = self._workdir()
        target = workdir / f"page_{page_no:03d}.png"
        ok, encoded = cv2.imencode(".png", image)
        if not ok:
            raise RuntimeError("页面图像编码失败")
        target.write_bytes(encoded.tobytes())
        try:
            return self._run(workdir, [target])[0]
        finally:
            shutil.rmtree(workdir, ignore_errors=True)

    def parse_many(self, images: list[np.ndarray]) -> list[OcrResult]:
        """多页一次进一个 MinerU 进程，省掉重复加载模型的开销。"""
        workdir = self._workdir()
        targets: list[Path] = []
        try:
            for index, image in enumerate(images, start=1):
                ok, encoded = cv2.imencode(".png", image)
                if not ok:
                    raise RuntimeError("页面图像编码失败")
                target = workdir / f"page_{index:03d}.png"
                target.write_bytes(encoded.tobytes())
                targets.append(target)
            return self._run(workdir, targets)
        finally:
            shutil.rmtree(workdir, ignore_errors=True)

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
                "MINERU_MODEL_SOURCE": env.get("MINERU_MODEL_SOURCE", "modelscope"),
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

    def _to_result(self, middle_path: Path) -> OcrResult:
        payload = json.loads(middle_path.read_text(encoding="utf-8"))
        blocks: list[OcrBlock] = []
        for page in payload.get("pdf_info", []):
            page_no = int(page.get("page_idx", 0)) + 1
            for block in page.get("para_blocks", []):
                type_name = str(block.get("type") or "text")
                if type_name in {"image", "figure", "table_caption"}:
                    continue
                # 逐行输出：下游的切题（栏检测 + 行距聚类 + 题号正则）按行工作，
                # 段落级合并会把整页正文糊成一块，反而切不开题。
                for line in block.get("lines", []):
                    text_parts: list[str] = []
                    confidence = 0.0
                    for span in line.get("spans", []):
                        content = str(span.get("content") or "").strip()
                        if content:
                            text_parts.append(content)
                        confidence = max(confidence, float(span.get("score") or 0.0))
                    text = " ".join(text_parts).strip()
                    if not text:
                        continue
                    bbox = line.get("bbox") or block.get("bbox") or [0, 0, 0, 0]
                    latex = text if type_name in FORMULA_TYPES else None
                    blocks.append(
                        OcrBlock(
                            text=text,
                            bbox=tuple(float(v) for v in bbox[:4]),
                            confidence=confidence or 0.9,
                            page_no=page_no,
                            latex=latex,
                        )
                    )
        return OcrResult(provider=self.name, blocks=blocks)

    # -- 缓存键 ---------------------------------------------------------
    @staticmethod
    def fingerprint(image: np.ndarray) -> str:
        return hashlib.sha256(image.tobytes()).hexdigest()[:16]
