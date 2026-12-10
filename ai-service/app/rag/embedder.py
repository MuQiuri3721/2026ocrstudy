from __future__ import annotations

import hashlib
import logging
from pathlib import Path
from typing import Protocol

import numpy as np

logger = logging.getLogger(__name__)

DEFAULT_DIM = 2048
ONNX_DIM = 512
ONNX_MAX_TOKENS = 512
QUERY_INSTRUCTION = "为这个句子生成表示以用于检索相关文章："


class Embedder(Protocol):
    dim: int

    def encode(self, texts: list[str]) -> np.ndarray:
        ...

    def encode_query(self, texts: list[str]) -> np.ndarray:
        ...


class HashingEmbedder:
    """确定性字符 n-gram 哈希向量：无模型文件时用于离线测试与演示。

    使用较大的哈希维度（2048）降低短文本的碰撞概率，保证知识点召回稳定。
    """

    def __init__(self, dim: int = DEFAULT_DIM) -> None:
        self.dim = dim

    def _encode_one(self, text: str) -> np.ndarray:
        vector = np.zeros(self.dim, dtype=np.float32)
        normalized = "".join(text.lower().split())
        if not normalized:
            return vector
        for n in (1, 2, 3):
            for index in range(len(normalized) - n + 1):
                gram = normalized[index:index + n]
                digest = hashlib.md5(gram.encode("utf-8")).hexdigest()
                vector[int(digest[:8], 16) % self.dim] += 1.0
        norm = float(np.linalg.norm(vector))
        return vector / norm if norm > 0 else vector

    def encode(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        return np.vstack([self._encode_one(text) for text in texts]).astype(np.float32)

    def encode_query(self, texts: list[str]) -> np.ndarray:
        return self.encode(texts)


class OnnxEmbedder:
    """bge-small-zh-v1.5 ONNX 推理；缺少模型或 tokenizer 时由工厂降级。"""

    def __init__(self, model_path: str | Path, tokenizer_path: str | Path, dim: int = ONNX_DIM) -> None:
        import onnxruntime as ort
        from tokenizers import Tokenizer

        self.dim = dim
        self._session = ort.InferenceSession(str(model_path), providers=["CPUExecutionProvider"])
        self._tokenizer = Tokenizer.from_file(str(tokenizer_path))
        self._tokenizer.enable_truncation(max_length=ONNX_MAX_TOKENS)
        self._input_names = {item.name for item in self._session.get_inputs()}

    def encode(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, self.dim), dtype=np.float32)
        # 大分片（数千张卡）一次性编码会撑爆内存，按 32 条小批量推理
        batch_size = 32
        outputs: list[np.ndarray] = []
        for start in range(0, len(texts), batch_size):
            batch = texts[start:start + batch_size]
            encodings = self._tokenizer.encode_batch(batch)
            max_len = max(len(item.ids) for item in encodings)
            input_ids = np.zeros((len(batch), max_len), dtype=np.int64)
            attention = np.zeros((len(batch), max_len), dtype=np.int64)
            for row, encoding in enumerate(encodings):
                length = len(encoding.ids)
                input_ids[row, :length] = encoding.ids
                attention[row, :length] = encoding.attention_mask

            feeds = {"input_ids": input_ids, "attention_mask": attention}
            if "token_type_ids" in self._input_names:
                feeds["token_type_ids"] = np.zeros_like(input_ids)
            outputs.append(self._session.run(None, feeds)[0][:, 0])
        pooled = np.vstack(outputs)
        # bge 系列官方使用 CLS pooling，而非 mean pooling
        norms = np.linalg.norm(pooled, axis=1, keepdims=True)
        return (pooled / np.clip(norms, 1e-6, None)).astype(np.float32)

    def encode_query(self, texts: list[str]) -> np.ndarray:
        """bge 检索建议给查询加指令前缀，文档侧仍用原始卡片文本编码。"""
        return self.encode([QUERY_INSTRUCTION + text for text in texts])


def _default_model_dir() -> Path:
    """仓库/镜像内置模型目录：ai-service/models/bge-small-zh-v1.5。"""
    return Path(__file__).resolve().parents[2] / "models" / "bge-small-zh-v1.5"


def _resolve_embedding_paths(
    model_path: str | Path | None, tokenizer_path: str | Path | None
) -> tuple[Path, Path]:
    if model_path and tokenizer_path:
        return Path(model_path), Path(tokenizer_path)
    from app.core.config import settings

    resolved_model = Path(model_path or settings.embedding_model_path)
    resolved_tokenizer = Path(tokenizer_path or settings.embedding_tokenizer_path)
    if not resolved_model.is_file() and not resolved_tokenizer.is_file():
        bundled = _default_model_dir()
        resolved_model = bundled / "model.onnx"
        resolved_tokenizer = bundled / "tokenizer.json"
    return resolved_model, resolved_tokenizer


def get_embedder(model_path: str | Path | None = None, tokenizer_path: str | Path | None = None) -> Embedder:
    """优先加载 ONNX bge-small-zh；未配置、文件缺失或加载失败时降级为 HashingEmbedder。"""
    resolved_model, resolved_tokenizer = _resolve_embedding_paths(model_path, tokenizer_path)
    if resolved_model.is_file() and resolved_tokenizer.is_file():
        try:
            return OnnxEmbedder(resolved_model, resolved_tokenizer)
        except Exception as exc:  # onnxruntime/tokenizers 缺失或模型损坏
            logger.warning("ONNX 嵌入模型加载失败，降级 HashingEmbedder: %s", exc)
    return HashingEmbedder()
