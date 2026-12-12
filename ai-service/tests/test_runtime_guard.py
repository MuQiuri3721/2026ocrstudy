"""原生运行时共存守卫：Paddle 与 ONNX 的 OpenMP 冲突必须在服务入口处化解。"""
from __future__ import annotations

import os

import app  # noqa: F401  触发 app/__init__.py


def test_kmp_duplicate_lib_ok_enabled_at_package_import() -> None:
    # 未显式设置时，服务入口应自动放行重复 OpenMP 运行时；
    # 否则 PaddleOCR + bge ONNX 会在同一进程内触发 OMP Error #15 并终止服务。
    assert os.environ.get("KMP_DUPLICATE_LIB_OK", "").upper() == "TRUE"
