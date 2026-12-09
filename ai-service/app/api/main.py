from fastapi import FastAPI

from app.api.routes import api_router
from app.core.config import settings
from app.core.logging import setup_logging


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

    return application


app = create_app()
