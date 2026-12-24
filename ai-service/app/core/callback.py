import json
import logging
import time

import httpx

from app.core.config import settings
from app.core.security import sign

logger = logging.getLogger(__name__)


def build_headers(body: bytes, trace_id: str | None = None) -> dict[str, str]:
    timestamp = str(int(time.time()))
    return {
        "Content-Type": "application/json",
        "X-Timestamp": timestamp,
        "X-Sign": sign(timestamp, body),
        "X-Trace-Id": trace_id or "-",
    }


def post_callback(payload: dict, trace_id: str | None = None, max_retries: int = 3,
                  base_delay: float = 0.5, timeout: float = 8.0) -> bool:
    """回调 Java，指数退避重试；失败只记日志，不影响任务主流程。"""
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    for attempt in range(max_retries):
        headers = build_headers(body, trace_id)
        try:
            with httpx.Client(timeout=timeout, trust_env=False) as client:
                response = client.post(settings.java_callback_url, content=body, headers=headers)
            if response.status_code < 500:
                if response.is_success:
                    return True
                logger.warning("callback rejected: status=%s body=%s", response.status_code, response.text[:200])
                return False
            logger.warning(
                "callback attempt %s server error: status=%s body=%s",
                attempt + 1,
                response.status_code,
                response.text[:200],
            )
        except Exception as exc:  # 网络异常按退避重试
            logger.warning("callback attempt %s failed: %s", attempt + 1, exc)
        if attempt < max_retries - 1:
            time.sleep(base_delay * (2 ** attempt))
    return False
