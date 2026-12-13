"""并发与幂等探针：多线程上传/建任务/重复重新归因，观察是否出现 5xx 或状态错乱。"""
from __future__ import annotations

import io
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
from PIL import Image

BASE = "http://127.0.0.1:8080"
ROOT = Path(__file__).resolve().parents[1]


def png_bytes(size=(700, 900), text: str = "concurrency") -> bytes:
    img = Image.new("RGB", size, "white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def main() -> int:
    client = httpx.Client(base_url=BASE, timeout=60, trust_env=False)
    token = client.post("/api/auth/login", json={"username": "demo", "password": "demo1234"}).json()["data"]["token"]
    headers = {"Authorization": f"Bearer {token}"}
    issues: list[str] = []

    def upload(i: int):
        data = png_bytes()
        r = client.post(
            "/api/files",
            headers=headers,
            files={"file": (f"并发_试卷_{i}.png", data, "image/png")},
        )
        return i, r.status_code, r.text

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(upload, range(12)))

    for i, code, body in results:
        if code != 200:
            issues.append(f"upload#{i} -> {code} {body}")

    file_ids = []
    for i, code, body in results:
        if code == 200:
            try:
                file_ids.append(json.loads(body)["data"]["fileId"])
            except Exception:
                issues.append(f"upload#{i} body unparsable")

    def create(fid: int):
        r = client.post(
            "/api/tasks",
            headers=headers,
            json={"fileId": fid, "subject": "math_high", "pageRange": "1-1", "parseMode": "fast"},
        )
        return fid, r.status_code, r.text

    with ThreadPoolExecutor(max_workers=5) as pool:
        created = list(pool.map(create, file_ids[:5]))

    task_ids = []
    for fid, code, body in created:
        if code in (200, 202):
            try:
                task_ids.append(json.loads(body)["data"]["id"])
            except Exception:
                issues.append(f"create(file={fid}) unparsable body")
        else:
            issues.append(f"create(file={fid}) -> {code} {body}")

    # 同一任务并发重新归因：只应有一个生效，其余被状态机拒绝
    if task_ids:
        tid = task_ids[0]

        def reanalyze(_):
            r = client.post(f"/api/tasks/{tid}/reanalyze", headers=headers, json={})
            return r.status_code

        with ThreadPoolExecutor(max_workers=4) as pool:
            codes = list(pool.map(reanalyze, range(4)))
        ok = sum(1 for c in codes if c == 200)
        print("concurrent reanalyze codes:", codes, "accepted =", ok)
        if ok > 1:
            issues.append(f"同一任务被并发重新归因 {ok} 次，缺少幂等/加锁")

    print("uploaded", len(file_ids), "tasks", len(task_ids))
    print("ISSUES", json.dumps(issues, ensure_ascii=False, indent=2) if issues else "none")
    return 0 if not issues else 1


if __name__ == "__main__":
    raise SystemExit(main())
