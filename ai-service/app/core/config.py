from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """运行期配置，全部来自环境变量。"""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "zhiyue-ai-service"
    env: str = "dev"
    data_dir: str = "/app/data"

    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_password: str = ""
    redis_db: int = 0

    internal_sign_secret: str = "dev_secret_change_me"
    java_callback_url: str = "http://localhost:8080/internal/callback"
    inline_exec_mode: bool = False

    embedding_model_path: str = ""
    embedding_tokenizer_path: str = ""

    ocr_provider: str = "mock_demo"
    baidu_ocr_api_key: str = ""
    baidu_ocr_secret_key: str = ""
    umi_ocr_base_url: str = ""
    ocr_timeout_sec: int = 10
    paddleocr_lang: str = "ch"
    paddleocr_device: str = "cpu"
    paddleocr_version: str = "PP-OCRv5"
    paddleocr_det_model: str = "PP-OCRv5_mobile_det"
    paddleocr_rec_model: str = "PP-OCRv5_mobile_rec"
    paddleocr_enable_mkldnn: bool = False

    vlm_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    vlm_api_key: str = ""
    vlm_model: str = "qwen3.5-ocr"
    vlm_timeout_sec: int = 15
    vlm_max_tokens: int = 600
    vlm_max_crops_per_page: int = 3
    vlm_max_crops_per_task: int = 5
    vlm_formula_enhance: bool = True
    # 精档逐题 VLM 精读预算（0 表示不限制；默认 30 题，防止整卷逐题外呼费用失控）
    precise_vlm_max_questions: int = 30

    # MinerU 精档解析：独立虚拟环境子进程调用，默认从 PATH 或 MINERU_EXE 解析可执行文件
    mineru_enabled: bool = True
    mineru_exe: str = ""
    mineru_cache_dir: str = ""
    mineru_timeout_sec: int = 600
    mineru_model_source: str = "modelscope"

    # 手写笔记识别：分块整页识别，主模型失败时回退 vlm_fallback（qwen3.5-plus 实测最稳）
    note_vlm_model: str = "qwen3.5-ocr"
    note_vlm_fallback_model: str = "qwen3.5-plus"
    note_vlm_timeout_sec: int = 60
    note_max_segments: int = 12

    llm_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    llm_api_key: str = ""
    llm_model: str = "qwen-plus"
    llm_timeout_sec: int = 30

    @property
    def redis_url(self) -> str:
        auth = f":{self.redis_password}@" if self.redis_password else ""
        return f"redis://{auth}{self.redis_host}:{self.redis_port}/{self.redis_db}"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
