"""uvicorn 启动入口：app.main:app 与 app.api.main:app 等价。"""
from app.api.main import app

__all__ = ["app"]
