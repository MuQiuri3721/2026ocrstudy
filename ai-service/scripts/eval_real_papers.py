"""真实公开试卷批次验收：上传 3 份 PDF，走完整 Celery 流水线并生成评测报告。"""
from __future__ import annotations

import argparse
import time
from datetime import datetime
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PAPERS = ROOT / "data" / "samples" / "real"
REPORT = ROOT / "docs" / "REAL_PAPER_EVAL.md"


def unwrap(response: httpx.Response) -> object:
    response.raise_for_status()
    return response.json()["data"]


def run_paper(client: httpx.Client, headers: dict, pdf: Path, subject: str, page_range: str) -> dict:
    started = time.time()
    with pdf.open("rb") as handle:
        uploaded = unwrap(client.post(
            "/api/files", headers=headers,
            files={"file": (pdf.name, handle, "application/pdf")},
        ))
    task = unwrap(client.post(
        "/api/tasks", headers=headers,
        json={"fileId": uploaded["fileId"], "subject": subject, "pageRange": page_range},
    ))
    status = "UNKNOWN"
    for _ in range(120):
        detail = unwrap(client.get(f"/api/tasks/{task['id']}", headers=headers))
        status = detail["status"]
        if status in {"SUCCEEDED", "PARTIAL", "FAILED"}:
            break
        time.sleep(3)
    questions = unwrap(client.get(f"/api/tasks/{task['id']}/questions", headers=headers))
    analysis = unwrap(client.get(f"/api/tasks/{task['id']}/analysis", headers=headers))
    cited = sum(1 for item in analysis.get("items", [])
                if item.get("claimsJson") and item.get("citationsJson"))
    error = None if status in {"SUCCEEDED", "PARTIAL"} else detail.get("errorMsg")
    return {
        "file": pdf.name,
        "taskId": task["id"],
        "taskNo": task["taskNo"],
        "status": status,
        "questions": len(questions),
        "cited": cited,
        "pages": uploaded.get("pageCount"),
        "seconds": round(time.time() - started, 1),
        "error": error,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:18089")
    parser.add_argument("--username", default="demo")
    parser.add_argument("--password", default="demo1234")
    parser.add_argument("--subject", default="math_high")
    parser.add_argument("--page-range", default="1-2")
    parser.add_argument("--papers", default=str(DEFAULT_PAPERS))
    args = parser.parse_args()

    papers = sorted(Path(args.papers).glob("*.pdf"))
    if not papers:
        raise SystemExit(f"no pdf found in {args.papers}")

    with httpx.Client(base_url=args.base_url, timeout=120) as client:
        login = unwrap(client.post(
            "/api/auth/login",
            json={"username": args.username, "password": args.password},
        ))
        headers = {"Authorization": f"Bearer {login['token']}"}
        rows = [run_paper(client, headers, pdf, args.subject, args.page_range) for pdf in papers]

    passed = all(row["status"] in {"SUCCEEDED", "PARTIAL"} and row["questions"] > 0 for row in rows)
    lines = [
        "# 真实公开试卷批次评测",
        "",
        f"- 执行时间：{datetime.now().isoformat(timespec='seconds')}",
        f"- 服务地址：`{args.base_url}`（Docker 全栈，MySQL + Redis + Celery + RapidOCR + qwen-plus）",
        f"- 样本来源：`data/samples/real/`，公开高考数学真题 PDF（CC BY 4.0，见同目录 `ATTRIBUTION.md`）",
        f"- 结论：{'PASS' if passed else 'FAIL'}",
        "",
        "| 试卷 | 页数 | 状态 | 题数 | 带引用归因 | 耗时(s) |",
        "|---|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| {row['file']} | {row['pages']} | {row['status']} | "
            f"{row['questions']} | {row['cited']} | {row['seconds']} |"
        )
    lines.extend([
        "",
        "## 说明",
        "",
        "- `PARTIAL` 表示部分断言被三层引用校验拒答，属于防幻觉预期行为；只要题目与引用归因落库即视为通过。",
        "- 原卷为公开试题，不含学生个人信息；流水线仍执行页眉 PII 白幕脱敏。",
        "- 复现：`python ai-service/scripts/eval_real_papers.py --base-url <地址>`。",
    ])
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"REAL_PAPERS {'PASS' if passed else 'FAIL'} count={len(rows)} report={REPORT}")
    for row in rows:
        print(row)
    if not passed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
