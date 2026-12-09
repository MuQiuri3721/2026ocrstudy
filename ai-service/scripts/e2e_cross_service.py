"""跨语言闭环联调：临时拉起 Python(INLINE 模式) 与 SpringBoot(demo)，真跑双向 HMAC 全链路。"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime
from io import BytesIO
from pathlib import Path

import httpx
from PIL import Image

AI_PORT = 18000
JAVA_PORT = 18080
SIGN_SECRET = "demo_hmac_secret"

ROOT = Path(__file__).resolve().parents[2]
AI_DIR = ROOT / "ai-service"
BACKEND_DIR = ROOT / "backend"
REPORT = ROOT / "docs" / "E2E_CROSS_SERVICE_REPORT.md"
CACHE = ROOT.parent / ".cache"
LOG_AI = CACHE / "e2e-ai.log"
LOG_JAVA = CACHE / "e2e-java.log"


def wait_http(url: str, timeout: int = 120) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            response = httpx.get(url, timeout=3)
            if response.status_code < 500:
                return
        except Exception:
            pass
        time.sleep(1)
    raise RuntimeError(f"服务未就绪: {url}")


def start_ai() -> subprocess.Popen:
    env = dict(os.environ)
    env.update({
        "INLINE_EXEC_MODE": "true",
        "INTERNAL_SIGN_SECRET": SIGN_SECRET,
        "JAVA_CALLBACK_URL": f"http://127.0.0.1:{JAVA_PORT}/internal/callback",
        "DATA_DIR": str(BACKEND_DIR / "data" / "demo"),
        "PYTHONIOENCODING": "utf-8",
    })
    log = LOG_AI.open("w", encoding="utf-8")
    return subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.api.main:app",
         "--host", "127.0.0.1", "--port", str(AI_PORT)],
        cwd=str(AI_DIR), env=env, stdout=log, stderr=subprocess.STDOUT,
    )


def start_java() -> subprocess.Popen:
    env = dict(os.environ)
    env.update({
        "AI_SERVICE_BASE_URL": f"http://127.0.0.1:{AI_PORT}",
        "INTERNAL_SIGN_SECRET": SIGN_SECRET,
    })
    log = LOG_JAVA.open("w", encoding="utf-8")
    command = (
        "mvn -q spring-boot:run "
        "-Dspring-boot.run.profiles=demo "
        f"-Dspring-boot.run.arguments=--server.port={JAVA_PORT}"
    )
    return subprocess.Popen(command, cwd=str(BACKEND_DIR), env=env,
                            stdout=log, stderr=subprocess.STDOUT, shell=True)


def stop(process: subprocess.Popen | None) -> None:
    if process is None:
        return
    subprocess.run(f"taskkill /F /T /PID {process.pid}", shell=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def make_png() -> bytes:
    image = Image.new("RGB", (800, 1000), "white")
    buffer = BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue() + b"EXIF_FAKE_MARKER"


def newest_upload() -> Path:
    root = BACKEND_DIR / "data" / "demo" / "uploads"
    files = sorted(root.rglob("*"), key=lambda p: p.stat().st_mtime if p.is_file() else 0)
    files = [path for path in files if path.is_file()]
    if not files:
        raise RuntimeError("未找到上传落盘文件")
    return files[-1]


def main() -> None:
    CACHE.mkdir(parents=True, exist_ok=True)
    started = datetime.now()
    ai = java = None
    steps: list[tuple[str, bool, str]] = []
    try:
        ai = start_ai()
        java = start_java()
        wait_http(f"http://127.0.0.1:{AI_PORT}/health")
        steps.append(("Python FastAPI 启动（INLINE_EXEC_MODE）", True, f"port={AI_PORT}"))
        wait_http(f"http://127.0.0.1:{JAVA_PORT}/api/health", timeout=180)
        steps.append(("SpringBoot demo 启动", True, f"port={JAVA_PORT}"))

        client = httpx.Client(base_url=f"http://127.0.0.1:{JAVA_PORT}", timeout=20)
        login = client.post("/api/auth/login", json={"username": "demo", "password": "demo1234"})
        login.raise_for_status()
        token = login.json()["data"]["token"]
        headers = {"Authorization": f"Bearer {token}"}
        steps.append(("登录 demo 获取 JWT", True, "username=demo"))

        original = make_png()
        upload = client.post("/api/files", headers=headers,
                             files={"file": ("e2e-paper.png", original, "image/png")})
        upload.raise_for_status()
        file_id = upload.json()["data"]["fileId"]
        steps.append(("上传含伪造 EXIF 标记的 PNG", True, f"fileId={file_id}"))

        stored = newest_upload()
        stored_bytes = stored.read_bytes()
        exif_stripped = b"EXIF_FAKE_MARKER" not in stored_bytes and stored_bytes[:4] == b"\x89PNG"
        steps.append(("落盘后 EXIF 已剥离且仍为 PNG", exif_stripped,
                      f"{stored.relative_to(ROOT)} size={len(stored_bytes)}"))

        created = client.post("/api/tasks", headers=headers,
                              json={"fileId": file_id, "subject": "math_high", "pageRange": "1-1"})
        created.raise_for_status()
        task = created.json()["data"]
        task_id, task_no = task["id"], task["taskNo"]
        steps.append(("Java 创建任务并 HMAC 投递 FastAPI", True, f"taskNo={task_no}"))

        final_status = "UNKNOWN"
        for _ in range(90):
            detail = client.get(f"/api/tasks/{task_id}", headers=headers).json()["data"]
            final_status = detail["status"]
            if final_status in {"SUCCEEDED", "PARTIAL", "FAILED"}:
                break
            time.sleep(1)
        steps.append(("Python 回调推动 Java 状态到终态", final_status == "SUCCEEDED",
                      f"status={final_status}"))

        inline = httpx.get(f"http://127.0.0.1:{AI_PORT}/internal/tasks/{task_no}", timeout=5)
        steps.append(("FastAPI 侧任务状态一致", inline.status_code == 200,
                      f"status={inline.json().get('status')}"))

        analysis = client.get(f"/api/tasks/{task_id}/analysis", headers=headers)
        steps.append(("拉取整卷分析", analysis.status_code == 200,
                      f"http={analysis.status_code}"))
        markdown = client.get(f"/api/tasks/{task_id}/export/markdown", headers=headers)
        steps.append(("导出 Markdown", markdown.status_code == 200 and len(markdown.content) > 0,
                      f"bytes={len(markdown.content)}"))
    except Exception as exc:
        steps.append(("执行异常", False, str(exc)))
    finally:
        stop(java)
        stop(ai)

    passed = all(item[1] for item in steps)
    lines = [
        "# 跨语言双向 HMAC 闭环联调报告",
        "",
        f"- 执行时间：{started.isoformat(timespec='seconds')}",
        f"- 结论：{'PASS' if passed else 'FAIL'}",
        f"- Python：`INLINE_EXEC_MODE=true`，无 Redis 依赖",
        f"- Java：`demo` profile，H2 内存库 + 种子数据",
        f"- 签名算法：HMAC-SHA256(timestamp + `\\n` + raw_body)",
        "",
        "| 步骤 | 结果 | 说明 |",
        "|---|---|---|",
    ]
    for name, ok, detail in steps:
        lines.append(f"| {name} | {'PASS' if ok else 'FAIL'} | {detail} |")
    lines.extend([
        "",
        "## 复现命令",
        "",
        "```powershell",
        "python ai-service/scripts/e2e_cross_service.py",
        "```",
    ])
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"E2E {'PASS' if passed else 'FAIL'} steps={len(steps)} report={REPORT}")
    for name, ok, detail in steps:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name} - {detail}")
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
