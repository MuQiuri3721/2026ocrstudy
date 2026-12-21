"""测试环境隔离：防止本地 ai-service/.env 真实 API Key 或 INLINE 模式污染离线自动化单元测试。"""
from __future__ import annotations

import pytest

from app.core.config import settings
from app.pipelines.orchestrator import get_default_pipeline


@pytest.fixture(autouse=True, scope="session")
def _isolate_test_settings():
    settings.inline_exec_mode = False
    settings.internal_sign_secret = "dev_secret_change_me"
    settings.ocr_provider = "mock_demo"
    settings.baidu_ocr_api_key = ""
    settings.baidu_ocr_secret_key = ""
    settings.umi_ocr_base_url = ""
    settings.vlm_api_key = ""
    settings.llm_api_key = ""
    get_default_pipeline.cache_clear()
    yield
    get_default_pipeline.cache_clear()


class MemoryRedis:
    """Redis I/O stub: serialize WATCH transactions, leaving version policy in production code."""
    def __init__(self):
        import threading
        self.store = {}
        self.lock = threading.RLock()

    def get(self, key):
        with self.lock:
            return self.store.get(key)

    def set(self, key, value, ex=None):
        with self.lock:
            self.store[key] = value

    def pipeline(self):
        redis = self

        class Pipeline:
            def __enter__(self):
                redis.lock.acquire()
                self.pending = []
                return self

            def __exit__(self, *args):
                redis.lock.release()

            def watch(self, key):
                pass

            def get(self, key):
                return redis.get(key)

            def multi(self):
                pass

            def set(self, key, value, ex=None):
                self.pending.append((key, value, ex))

            def execute(self):
                for key, value, ex in self.pending:
                    redis.set(key, value, ex)
                return [True] * len(self.pending)

        return Pipeline()
