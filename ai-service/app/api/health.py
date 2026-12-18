import json
import time

import redis
from fastapi import APIRouter

from app.core.config import settings

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    if settings.inline_exec_mode:
        return {
            "service": settings.app_name,
            "status": "UP",
            "env": settings.env,
            "redis": "SKIPPED_INLINE",
            "inlineExecMode": True,
            "redisError": None,
            "timestamp": int(time.time()),
        }

    redis_ok = True
    redis_error = None
    try:
        client = redis.Redis(
            host=settings.redis_host,
            port=settings.redis_port,
            password=settings.redis_password or None,
            db=settings.redis_db,
            socket_timeout=2,
        )
        client.ping()
    except Exception as exc:  # pragma: no cover - 运行期环境差异
        redis_ok = False
        redis_error = str(exc)

    return {
        "service": settings.app_name,
        "status": "UP" if redis_ok else "DEGRADED",
        "env": settings.env,
        "redis": "UP" if redis_ok else "DOWN",
        "inlineExecMode": False,
        "redisError": redis_error,
        "timestamp": int(time.time()),
    }


@router.get("/health/ready")
def ready() -> dict:
    # 延迟导入：健康检查不需要加载 OCR 引擎，只报告依赖是否就绪
    from app.pipelines.ocr_adapter import is_paddleocr_available, is_rapidocr_available

    return {
        "ready": True,
        "dataDir": settings.data_dir,
        "ocrProvider": settings.ocr_provider,
        "ocrAvailable": {
            "paddleocr": is_paddleocr_available(),
            "rapidocr": is_rapidocr_available(),
            "baidu": bool(settings.baidu_ocr_api_key and settings.baidu_ocr_secret_key),
            "umiOcr": bool(settings.umi_ocr_base_url),
        },
    }
