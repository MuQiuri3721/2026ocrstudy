"""按执行轮次原子更新状态，旧 worker 和重复投递不能覆盖新一轮结果。"""
import json
import time

from redis.exceptions import WatchError

STATUS_TTL = 7 * 24 * 3600
TERMINAL = {"SUCCEEDED", "PARTIAL", "FAILED"}


class SupersededTask(RuntimeError):
    """当前执行已被用户重试或重新归因替代。"""


def write_task_status(client, task_no: str, retry_count: int, fields: dict, *, mode: str = "update") -> bool:
    """register 清除旧轮次；begin 清除本轮暂存；update 仅合并当前轮次。

    WATCH/MULTI 将版本检查和写入放进同一个 CAS，避免旧 worker 的读改写竞争。
    """
    key = f"task:{task_no}:status"
    while True:
        with client.pipeline() as pipe:
            try:
                pipe.watch(key)
                raw = pipe.get(key)
                current = json.loads(raw) if raw else {}
                current_retry = int(current.get("retryCount", 0))
                if raw and (current_retry > retry_count or (mode == "register" and current_retry == retry_count)):
                    return False
                if mode in {"begin", "update"} and raw and current_retry == retry_count and current.get("status") in TERMINAL:
                    return False
                data = {} if mode in {"register", "begin"} or current_retry < retry_count else current
                data.update(fields)
                data.update(taskNo=task_no, retryCount=retry_count, updatedAt=int(time.time()))
                pipe.multi()
                pipe.set(key, json.dumps(data, ensure_ascii=False), ex=STATUS_TTL)
                pipe.execute()
                return True
            except WatchError:
                continue
