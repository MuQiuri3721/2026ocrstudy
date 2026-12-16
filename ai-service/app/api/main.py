import logging
import sys
import threading

import numpy as np
from fastapi import FastAPI

from app.api.routes import api_router
from app.core.config import settings
from app.core.logging import setup_logging

logger = logging.getLogger(__name__)


def _warmup_pipeline() -> None:
    """预热 OCR 与检索：冷启动首个上传要等模型加载，实测可多花 1 分钟以上。"""
    try:
        from app.pipelines.orchestrator import get_default_pipeline

        pipeline = get_default_pipeline()
        adapter = getattr(pipeline, "adapter", None)
        if adapter is not None and hasattr(adapter, "parse_image"):
            dummy = np.full((480, 640, 3), 255, dtype=np.uint8)
            adapter.parse_image(dummy, page_no=1)
        logger.info("pipeline warmup done")
    except Exception:  # noqa: BLE001 - 预热失败不影响正常请求
        logger.warning("pipeline warmup failed", exc_info=True)


def create_app() -> FastAPI:
    setup_logging()
    application = FastAPI(
        title="知阅启思 AI Service",
        version="0.1.0",
        description="图像矫正、OCR 适配、检索与生成编排",
    )
    application.include_router(api_router)

    @application.get("/")
    def root() -> dict:
        return {"service": settings.app_name, "docs": "/docs", "health": "/health"}

    # 后台线程预热，避免首个上传等待 OCR 模型加载；单测里不预热，避免拖慢与假阳性
    if "pytest" not in sys.modules:
        threading.Thread(target=_warmup_pipeline, name="warmup", daemon=True).start()
    return application


app = create_app()
