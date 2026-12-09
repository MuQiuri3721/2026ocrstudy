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

    ocr_provider: str = "mock_demo"
    ocr_timeout_sec: int = 10
    vlm_timeout_sec: int = 8
    llm_timeout_sec: int = 15
    vlm_max_crops_per_task: int = 5

    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = "deepseek-chat"

    @property
    def redis_url(self) -> str:
        auth = f":{self.redis_password}@" if self.redis_password else ""
        return f"redis://{auth}{self.redis_host}:{self.redis_port}/{self.redis_db}"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
