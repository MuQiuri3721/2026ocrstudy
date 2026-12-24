"""进程内复用的 Redis 连接池管理，避免高频健康检查与任务进度更新泄漏连接。"""
from threading import Lock

import redis

from app.core.config import settings

_LOCK = Lock()
_CLIENTS: dict[tuple[str, int, str, int, int], redis.Redis] = {}


def get_redis_client(*, socket_timeout: int = 3) -> redis.Redis:
    """按连接参数复用带上限的 ConnectionPool，避免频繁创建短命池。"""
    key = (
        settings.redis_host,
        int(settings.redis_port),
        settings.redis_password or "",
        int(settings.redis_db),
        int(socket_timeout),
    )
    with _LOCK:
        client = _CLIENTS.get(key)
        if client is None:
            pool = redis.ConnectionPool(
                host=settings.redis_host,
                port=settings.redis_port,
                password=settings.redis_password or None,
                db=settings.redis_db,
                decode_responses=True,
                socket_timeout=socket_timeout,
                max_connections=32,
                health_check_interval=30,
            )
            client = redis.Redis(connection_pool=pool)
            _CLIENTS[key] = client
        return client
