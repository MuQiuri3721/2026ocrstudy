"""对正在运行的三端（8080 / 8000 / 5173）跑一遍真实用户链路，逐步打印结果。

用法：python tools/e2e_live.py [--subject math_high] [--file 相对路径] [--mode fast]
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
BASE = "http://127.0.0.1:8080"
DEFAULT_FILE = ROOT / "data" / "samples" / "papers" / "answered" / "P01_answered.png"


def pct(value: float) -> str:
    return f"{value * 100:.1f}%"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--subject", default="math_high")
    parser.add_argument("--file", default=str(DEFAULT_FILE))
    parser.add_argument("--mode", default="fast")
    args = parser.parse_args()

    steps: list[tuple[str, bool, str]] = []
    client = httpx.Client(base_url=BASE, timeout=60.0)

    def step(name: str, ok: bool, note: str = "") -> None:
        steps.append((name, ok, note))
        print(f"[{'PASS' if ok else 'FAIL'}] {name} {note}")

    # 1 登录
    r = client.post("/api/auth/login", json={"username": "demo", "password": "demo1234"})
    ok = r.status_code == 200 and r.json().get("code") == 0
    token = r.json()["data"]["token"] if ok else ""
    headers = {"Authorization": f"Bearer {token}"}
    step("登录", ok, f"user={r.json().get('data', {}).get('username') if ok else r.text[:60]}")

    # 2 学科
    r = client.get("/api/subjects", headers=headers)
    subjects = r.json().get("data") or []
    step("学科列表", r.status_code == 200 and len(subjects) >= 28, f"{len(subjects)} 个")

    # 3 上传
    path = Path(args.file)
    if not path.exists():
        step("上传", False, f"文件不存在 {path}")
        return 1
    with path.open("rb") as handle:
        r = client.post("/api/files", headers=headers, files={"file": (path.name, handle, "image/png")})
    ok = r.status_code == 200 and r.json().get("code") == 0
    file_id = r.json()["data"]["fileId"] if ok and "fileId" in r.json().get("data", {}) else (
        r.json()["data"]["id"] if ok else None
    )
    step("上传", ok, f"fileId={file_id} size={path.stat().st_size}")

    # 4 建任务
    body = {"fileId": file_id, "subject": args.subject, "pageRange": "1-1", "parseMode": args.mode}
    r = client.post("/api/tasks", headers=headers, json=body)
    ok = r.status_code == 200 and r.json().get("code") == 0
    task = r.json().get("data") or {} if ok else {}
    task_id = task.get("id")
    step("建任务", ok, f"taskId={task_id} taskNo={task.get('taskNo')} status={task.get('status')}")

    # 5 轮询
    deadline = time.time() + 300
    status = ""
    while time.time() < deadline:
        r = client.get(f"/api/tasks/{task_id}", headers=headers)
        status = (r.json().get("data") or {}).get("status", "")
        if status in {"SUCCEEDED", "PARTIAL", "FAILED"}:
            break
        time.sleep(2)
    detail = r.json().get("data") or {}
    step("解析完成", status in {"SUCCEEDED", "PARTIAL"}, f"status={status} 用时约 {int(300 - (deadline - time.time()))}s")

    # 6 题目
    r = client.get(f"/api/tasks/{task_id}/questions", headers=headers)
    questions = r.json().get("data") or []
    answered = sum(1 for q in questions if q.get("answerText"))
    marks: dict[str, int] = {}
    for q in questions:
        key = q.get("markType") or q.get("mark") or "none"
        marks[key] = marks.get(key, 0) + 1
    step("题目与批改", bool(questions), f"{len(questions)} 题，有作答 {answered}，标记 {marks}")

    # 7 归因
    r = client.get(f"/api/tasks/{task_id}/analysis", headers=headers)
    analysis = r.json().get("data") or {}
    items = analysis.get("items") or analysis.get("analyses") or []
    refused = sum(1 for item in items if item.get("refused") or item.get("isRefused"))
    step("归因分析", r.status_code == 200 and bool(items), f"{len(items)} 条，拒答 {refused}")

    # 8 报告导出（text/markdown）
    r = client.get(f"/api/tasks/{task_id}/export/markdown", headers=headers)
    text = r.text
    raw_json = text.count('"claim_id"') + text.count('"chunk_codes"')
    step("报告导出", r.status_code == 200 and len(text) > 300, f"{len(text)} 字符，原始 JSON 片段 {raw_json} 处")

    # 9 学习热力图
    r = client.get("/api/analytics/study-heatmap?days=90", headers=headers)
    data = r.json().get("data") or {}
    step("热力图", r.status_code == 200, f"累计 {data.get('totalEvents')} 次")

    # 10 多卷对比
    r = client.get("/api/analytics/exam-comparison?limit=5", headers=headers)
    data = r.json().get("data") or {}
    step("多卷对比", r.status_code == 200, f"{data.get('examCount')} 份")

    # 11 复习卷 PDF
    r = client.get(f"/api/export/practice-sheet/pdf?taskId={task_id}", headers=headers)
    step("复习卷导出", r.status_code == 200 and len(r.content) > 1000, f"{r.status_code} {len(r.content)} 字节")

    failed = [name for name, ok, _ in steps if not ok]
    print("\nSUMMARY", json.dumps({"steps": len(steps), "failed": failed}, ensure_ascii=False))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
