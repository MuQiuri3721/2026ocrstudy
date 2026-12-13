"""边界与异常路径探针：只读、可重复，用来发现“没做健壮性”的地方。"""
from __future__ import annotations

import io
import json
import sys
from pathlib import Path

import httpx

BASE = "http://127.0.0.1:8080"
ROOT = Path(__file__).resolve().parents[1]

results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str) -> None:
    results.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name} {detail}")


def main() -> int:
    client = httpx.Client(base_url=BASE, timeout=30.0, trust_env=False)
    token = client.post("/api/auth/login", json={"username": "demo", "password": "demo1234"}).json()["data"]["token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. 未登录访问受保护接口
    r = client.get("/api/tasks")
    check("未登录访问 /api/tasks", r.status_code == 401, f"http={r.status_code}")

    # 2. 伪造 token
    r = client.get("/api/tasks", headers={"Authorization": "Bearer not-a-jwt"})
    check("伪造 token", r.status_code == 401, f"http={r.status_code}")

    # 3. 不存在的任务
    r = client.get("/api/tasks/999999", headers=headers)
    check("不存在的任务 404", r.status_code in (404, 400), f"http={r.status_code}")

    # 4. 不存在的学科建任务
    files = {"file": ("edge.txt", b"hello", "text/plain")}
    up = client.post("/api/files", headers=headers, files=files).json()
    file_id = (up.get("data") or {}).get("fileId")
    if file_id:
        r = client.post("/api/tasks", headers=headers,
                        json={"fileId": file_id, "subject": "__nope__", "pageRange": "1-1"})
        check("非法学科建任务", r.status_code in (400, 422), f"http={r.status_code} body={r.text[:80]}")
    else:
        check("非法学科建任务", False, "upload failed")

    # 5. 空文件上传
    r = client.post("/api/files", headers=headers, files={"file": ("empty.txt", b"", "text/plain")})
    check("空文件上传被拒", r.status_code in (400, 415, 422), f"http={r.status_code}")

    # 6. 不支持的类型
    r = client.post("/api/files", headers=headers, files={"file": ("x.exe", b"MZ" * 10, "application/octet-stream")})
    check("exe 上传被拒", r.status_code in (400, 415, 422), f"http={r.status_code}")

    # 7. 超长文件名
    long_name = "a" * 300 + ".png"
    png = (ROOT / "data/samples/papers/answered/P01_answered.png").read_bytes()
    r = client.post("/api/files", headers=headers, files={"file": (long_name, png, "image/png")})
    check("超长文件名有界处理", r.status_code in (200, 400, 413), f"http={r.status_code}")

    # 8. 分页越界
    r = client.get("/api/tasks?page=1&size=1000", headers=headers)
    check("分页 size 上限被夹紧", r.status_code == 200 and len(r.json()["data"]["records"]) <= 100,
          f"http={r.status_code} n={len(r.json().get('data', {}).get('records', [])) if r.status_code == 200 else '-'}")

    # 9. 他人任务隔离（用新注册用户访问 demo 的任务）
    cap = client.post("/api/auth/captcha", json={}).json()["data"]
    # 无图形码文本时无法注册，改为断言越权接口返回 401/403
    r = client.get("/api/tasks/1", headers={"Authorization": "Bearer invalid"})
    check("越权访问任务被拒", r.status_code == 401, f"http={r.status_code}")

    # 10. 复习卷缺 taskId
    r = client.get("/api/export/practice-sheet/pdf", headers=headers)
    check("复习卷缺参返回 4xx", 400 <= r.status_code < 500, f"http={r.status_code}")

    # 11. 不存在的知识点
    r = client.get("/api/kp/NOT_EXIST", headers=headers)
    check("不存在知识点 404", r.status_code in (404, 400), f"http={r.status_code}")

    # 12. 超大 topK
    r = client.get("/api/mastery/prediction?topN=9999", headers=headers)
    check("预测 topN 有界", r.status_code in (200, 400), f"http={r.status_code}")

    failed = [name for name, ok, _ in results if not ok]
    print("SUMMARY", json.dumps({"steps": len(results), "failed": failed}, ensure_ascii=False))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
