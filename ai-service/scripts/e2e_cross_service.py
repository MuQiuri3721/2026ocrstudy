"""跨语言闭环联调：临时拉起 Python(INLINE 模式) 与 SpringBoot(demo)，真跑双向 HMAC 全链路。"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from io import BytesIO
from pathlib import Path

import httpx
from PIL import Image, ImageDraw

AI_PORT = 18000
JAVA_PORT = 18080
SIGN_SECRET = "demo_hmac_secret"

ROOT = Path(__file__).resolve().parents[2]
AI_DIR = ROOT / "ai-service"
BACKEND_DIR = ROOT / "backend"
REPORT = ROOT / "docs" / "E2E_CROSS_SERVICE_REPORT.md"
SUBJECTS_ROOT = ROOT / "data" / "knowledge" / "subjects"
CACHE = ROOT.parent / ".cache"
LOG_AI = CACHE / "e2e-ai.log"
LOG_JAVA = CACHE / "e2e-java.log"
LOG_WORKER = CACHE / "e2e-celery.log"

sys.path.insert(0, str(AI_DIR))
from app.pipelines.subject_templates import SUBJECT_LABELS  # noqa: E402


def subject_chunk_codes(subject: str) -> set[str]:
    path = SUBJECTS_ROOT / subject / "chunks.json"
    chunks = json.loads(path.read_text(encoding="utf-8"))
    return {chunk["chunk_code"] for chunk in chunks}


def subject_kp_codes(subject: str) -> set[str]:
    path = SUBJECTS_ROOT / subject / "taxonomy.json"
    taxonomy = json.loads(path.read_text(encoding="utf-8"))
    return {point["code"] for point in taxonomy["points"]}


def cited_chunk_codes(items: list[dict]) -> set[str]:
    codes: set[str] = set()
    for item in items:
        raw = item.get("citationsJson")
        if not raw:
            continue
        try:
            citations = json.loads(raw)
        except (TypeError, json.JSONDecodeError):
            continue
        for citation in citations if isinstance(citations, list) else []:
            for code in citation.get("chunk_codes") or []:
                codes.add(str(code))
    return codes



def wait_http(url: str, timeout: int = 300) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            response = httpx.get(url, timeout=10, trust_env=False)
            if response.status_code < 500:
                return
        except Exception:
            pass
        time.sleep(1)
    raise RuntimeError(f"服务未就绪: {url}")


def start_ai(mode: str) -> subprocess.Popen:
    env = dict(os.environ)
    env.update({
        "INLINE_EXEC_MODE": "true" if mode == "inline" else "false",
        "INTERNAL_SIGN_SECRET": SIGN_SECRET,
        "JAVA_CALLBACK_URL": f"http://127.0.0.1:{JAVA_PORT}/internal/callback",
        "DATA_DIR": str(BACKEND_DIR / "data" / "demo"),
        # E2E 默认使用确定性 mock OCR/LLM；E2E_REAL_LLM=1 才透传真实 Key
        "OCR_PROVIDER": os.environ.get("E2E_OCR_PROVIDER", "mock_demo"),
        "LLM_API_KEY": os.environ.get("LLM_API_KEY", "") if os.environ.get("E2E_REAL_LLM") == "1" else "",
        "VLM_API_KEY": os.environ.get("VLM_API_KEY", "") if os.environ.get("E2E_REAL_LLM") == "1" else "",
        "PYTHONIOENCODING": "utf-8",
    })
    log = LOG_AI.open("w", encoding="utf-8")
    return subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.api.main:app",
         "--host", "127.0.0.1", "--port", str(AI_PORT)],
        cwd=str(AI_DIR), env=env, stdout=log, stderr=subprocess.STDOUT,
    )


def start_worker() -> subprocess.Popen:
    env = dict(os.environ)
    env.update({
        "INTERNAL_SIGN_SECRET": SIGN_SECRET,
        "JAVA_CALLBACK_URL": f"http://127.0.0.1:{JAVA_PORT}/internal/callback",
        "DATA_DIR": str(BACKEND_DIR / "data" / "demo"),
        "OCR_PROVIDER": os.environ.get("E2E_OCR_PROVIDER", "mock_demo"),
        "LLM_API_KEY": os.environ.get("LLM_API_KEY", "") if os.environ.get("E2E_REAL_LLM") == "1" else "",
        "VLM_API_KEY": os.environ.get("VLM_API_KEY", "") if os.environ.get("E2E_REAL_LLM") == "1" else "",
        "PYTHONIOENCODING": "utf-8",
    })
    log = LOG_WORKER.open("w", encoding="utf-8")
    return subprocess.Popen(
        [sys.executable, "-m", "celery", "-A", "app.workers.celery_app.celery_app",
         "worker", "-Q", "vision,agent", "-c", "1", "--pool=solo", "-l", "info"],
        cwd=str(AI_DIR), env=env, stdout=log, stderr=subprocess.STDOUT,
    )


def start_java() -> subprocess.Popen:
    env = dict(os.environ)
    env.update({
        "AI_SERVICE_BASE_URL": f"http://127.0.0.1:{AI_PORT}",
        "INTERNAL_SIGN_SECRET": SIGN_SECRET,
    })
    # 沙盒里 %TEMP% 不可写，Tomcat 建临时目录会 AccessDenied；指到仓库内可写目录
    tmp_dir = BACKEND_DIR.parent / ".cache" / "tmp"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    java_opts = env.get("JAVA_TOOL_OPTIONS", "")
    if "java.io.tmpdir" not in java_opts:
        env["JAVA_TOOL_OPTIONS"] = (java_opts + f" -Djava.io.tmpdir={tmp_dir}").strip()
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
    draw = ImageDraw.Draw(image)
    draw.line((760, 128, 804, 172), fill="red", width=6)
    draw.line((804, 128, 760, 172), fill="red", width=6)
    draw.line([(756, 350), (776, 370), (806, 322)], fill="red", width=6)
    draw.ellipse((762, 528, 806, 572), outline="red", width=4)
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
    parser = argparse.ArgumentParser(description="跨语言双向 HMAC 闭环联调")
    parser.add_argument("--mode", choices=("inline", "celery"), default="inline")
    parser.add_argument("--subject", choices=sorted(SUBJECT_LABELS), default="math_high")
    parser.add_argument("--report", type=Path, default=None)
    args = parser.parse_args()
    mode = args.mode
    subject = args.subject
    label = SUBJECT_LABELS[subject]
    report_path = args.report or (
        REPORT if mode == "inline" else ROOT / "docs" / "E2E_CELERY_MODE_REPORT.md"
    )
    expected_chunks = subject_chunk_codes(subject)
    expected_kps = subject_kp_codes(subject)

    CACHE.mkdir(parents=True, exist_ok=True)
    started = datetime.now()
    ai = java = worker = None
    steps: list[tuple[str, bool, str]] = []
    try:
        worker = start_worker() if mode == "celery" else None
        ai = start_ai(mode)
        java = start_java()
        wait_http(f"http://127.0.0.1:{AI_PORT}/health")
        if worker is not None:
            time.sleep(4)
            steps.append(("Python FastAPI + Celery Worker 启动（Redis 队列）", True,
                          f"api={AI_PORT} queue=vision,agent"))
        else:
            steps.append(("Python FastAPI 启动（INLINE_EXEC_MODE）", True, f"port={AI_PORT}"))
        wait_http(f"http://127.0.0.1:{JAVA_PORT}/api/health", timeout=180)
        steps.append(("SpringBoot demo 启动", True, f"port={JAVA_PORT}"))

        client = httpx.Client(base_url=f"http://127.0.0.1:{JAVA_PORT}", timeout=20, trust_env=False)
        login = client.post("/api/auth/login", json={"username": "demo", "password": "demo1234"})
        login.raise_for_status()
        token = login.json()["data"]["token"]
        headers = {"Authorization": f"Bearer {token}"}
        review_before = len(client.get("/api/review/today", headers=headers).json()["data"])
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
                              json={"fileId": file_id, "subject": subject, "pageRange": "1-1"})
        created.raise_for_status()
        task = created.json()["data"]
        task_id, task_no = task["id"], task["taskNo"]
        steps.append((f"Java 创建 {subject} 任务并 HMAC 投递 FastAPI", task.get("subject") == subject,
                      f"taskNo={task_no} subject={task.get('subject')}"))

        final_status = "UNKNOWN"
        for _ in range(90):
            detail = client.get(f"/api/tasks/{task_id}", headers=headers).json()["data"]
            final_status = detail["status"]
            if final_status in {"SUCCEEDED", "PARTIAL", "FAILED"}:
                break
            time.sleep(1)
        steps.append(("Python 回调推动 Java 状态到终态", final_status == "SUCCEEDED",
                      f"status={final_status}"))

        inline = httpx.get(f"http://127.0.0.1:{AI_PORT}/internal/tasks/{task_no}", timeout=5, trust_env=False)
        steps.append(("FastAPI 侧任务状态一致", inline.status_code == 200,
                      f"status={inline.json().get('status')}"))

        questions_resp = client.get(f"/api/tasks/{task_id}/questions", headers=headers)
        questions = questions_resp.json().get("data") if questions_resp.status_code == 200 else []
        steps.append(("终态回调题目落库", questions_resp.status_code == 200 and len(questions) >= 1,
                      f"count={len(questions)}"))
        marks = {question.get("qid"): question.get("markType") for question in questions}
        steps.append(("红笔批改回传 wrong/correct/half",
                      {"wrong", "correct", "half"}.issubset(set(marks.values())),
                      f"marks={marks}"))
        question_kps = {code for question in questions for code in question.get("kpCodes") or []}
        steps.append((f"题目知识点严格属于 {subject} 学科分片",
                      bool(question_kps) and question_kps <= expected_kps,
                      f"kps={sorted(question_kps)}"))

        review_after = len(client.get("/api/review/today", headers=headers).json()["data"])
        steps.append(("错题自动入复习队列", review_after >= review_before + 2,
                      f"before={review_before} after={review_after}"))

        target = next(
            (question for question in questions if question.get("markType") not in {"wrong", "half"}),
            None,
        )
        if target is None:
            steps.append(("手动一键入队幂等", False, "no unqueued question"))
        else:
            first = client.post("/api/review/enqueue", headers=headers,
                                json={"questionId": target["id"]}).json().get("data", {})
            second = client.post("/api/review/enqueue", headers=headers,
                                 json={"questionId": target["id"]}).json().get("data", {})
            steps.append(("手动一键入队幂等", first.get("added") is True and second.get("added") is False,
                          f"questionId={target['id']} totalDue={second.get('totalDue')}"))

        analysis = client.get(f"/api/tasks/{task_id}/analysis", headers=headers)
        items = analysis.json().get("data", {}).get("items") or [] if analysis.status_code == 200 else []
        cited_codes = cited_chunk_codes(items)
        cited = sum(1 for item in items if item.get("claimsJson") and item.get("citationsJson"))
        steps.append(("归因与真实 chunk_code 引用落库", bool(items) and cited >= 1,
                      f"items={len(items)} cited={cited}"))
        steps.append((f"引用 chunk_code 全部属于 {subject} 分片",
                      bool(cited_codes) and cited_codes <= expected_chunks,
                      f"codes={sorted(cited_codes)}"))

        markdown = client.get(f"/api/tasks/{task_id}/export/markdown", headers=headers)
        markdown_text = markdown.text if markdown.status_code == 200 else ""
        steps.append(("导出 Markdown 研学报告 >= 500 字节",
                      markdown.status_code == 200 and len(markdown.content) >= 500
                      and subject in markdown_text,
                      f"bytes={len(markdown.content)} subjectInReport={subject in markdown_text}"))
    except Exception as exc:
        steps.append(("执行异常", False, str(exc)))
    finally:
        stop(java)
        stop(ai)
        stop(worker)

    passed = all(item[1] for item in steps)
    section = [
        f"## 学科闭环：{subject}（{label}）",
        "",
        f"- 执行时间：{started.isoformat(timespec='seconds')}",
        f"- 结论：{'PASS' if passed else 'FAIL'}",
        f"- 模式：{'INLINE_EXEC_MODE（无 Redis）' if mode == 'inline' else 'Celery Worker（Redis 队列）'}",
        f"- Python：{'FastAPI 后台线程编排' if mode == 'inline' else 'FastAPI + Celery Worker'}，任务经 HMAC 投递",
        f"- Java：`demo` profile，H2 内存库 + 种子数据",
        f"- 学科分片：`data/knowledge/subjects/{subject}/`"
        f"（知识点 {len(expected_kps)}、卡片 {len(expected_chunks)}）",
        f"- 签名算法：HMAC-SHA256(timestamp + `\\n` + raw_body)",
        "",
        "| 步骤 | 结果 | 说明 |",
        "|---|---|---|",
    ]
    for name, ok, detail in steps:
        section.append(f"| {name} | {'PASS' if ok else 'FAIL'} | {detail} |")
    section.extend([
        "",
        "### 复现命令",
        "",
        "```powershell",
        f"python ai-service/scripts/e2e_cross_service.py --mode {mode} --subject {subject}",
        "```",
    ])
    report_path.parent.mkdir(parents=True, exist_ok=True)
    existing = report_path.read_text(encoding="utf-8") if report_path.exists() else ""
    if existing.strip():
        content = existing.rstrip() + "\n\n" + "\n".join(section) + "\n"
    else:
        content = "# 跨语言双向 HMAC 闭环联调报告\n\n" + "\n".join(section) + "\n"
    report_path.write_text(content, encoding="utf-8")
    print(f"E2E {'PASS' if passed else 'FAIL'} subject={subject} steps={len(steps)} report={report_path}")
    for name, ok, detail in steps:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name} - {detail}")
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
