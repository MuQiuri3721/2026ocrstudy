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
