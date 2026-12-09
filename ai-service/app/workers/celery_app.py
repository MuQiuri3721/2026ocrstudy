from celery import Celery

from app.core.config import settings

celery_app = Celery("zhiyue", broker=settings.redis_url, backend=settings.redis_url)

celery_app.conf.update(
    imports=("app.workers.tasks",),
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="Asia/Shanghai",
    enable_utc=False,
    # P0：worker 崩溃时任务不丢，且不预取消息
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_reject_on_worker_lost=True,
    task_default_queue="vision",
    task_routes={
        "tasks.run_vision": {"queue": "vision"},
        "tasks.run_agent": {"queue": "agent"},
    },
    task_track_started=True,
)
