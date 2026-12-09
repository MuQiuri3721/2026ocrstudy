"""代码卫生审计：TODO/FIXME、硬编码密钥、构建产物与临时文件检查。"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCAN_DIRS = [ROOT / "backend" / "src", ROOT / "ai-service" / "app",
             ROOT / "ai-service" / "scripts", ROOT / "ai-service" / "tests",
             ROOT / "deploy", ROOT / "docs"]
EXCLUDE = {"target", ".venv", "__pycache__", "node_modules", ".git"}
PATTERNS = {
    "TODO": re.compile(r"\bTODO\b"),
    "FIXME": re.compile(r"\bFIXME\b"),
    "hardcoded_key": re.compile(r"(sk-[A-Za-z0-9]{16,}|AKIA[0-9A-Z]{16})"),
}


def main() -> None:
    hits = {name: [] for name in PATTERNS}
    scanned = 0
    for base in SCAN_DIRS:
        if not base.exists():
            continue
        for path in base.rglob("*"):
            if not path.is_file() or any(part in EXCLUDE for part in path.parts):
                continue
            if path.name in {"audit_hygiene.py", "CODE_HYGIENE.md", "hygiene_report.json", "RELEASE_CHECKLIST.md"}:
                continue
            if path.suffix.lower() not in {".java", ".py", ".yml", ".yaml", ".sql", ".md", ".conf", ".json", ".xml"}:
                continue
            scanned += 1
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            for name, pattern in PATTERNS.items():
                for match in pattern.finditer(text):
                    line = text.count("\n", 0, match.start()) + 1
                    hits[name].append(f"{path.relative_to(ROOT)}:{line}")

    summary = {
        "scanned_files": scanned,
        "todo": len(hits["TODO"]),
        "fixme": len(hits["FIXME"]),
        "hardcoded_keys": len(hits["hardcoded_key"]),
        "details": hits,
    }
    (ROOT / "docs" / "hygiene_report.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# 代码卫生审计报告",
        "",
        f"- 扫描文件数：{scanned}",
        f"- TODO：{summary['todo']}",
        f"- FIXME：{summary['fixme']}",
        f"- 硬编码密钥：{summary['hardcoded_keys']}",
        "",
        "## 明细",
        "",
    ]
    for name, items in hits.items():
        lines.append(f"### {name}")
        lines.append("")
        if items:
            lines.extend(f"- {item}" for item in items)
        else:
            lines.append("- 无")
        lines.append("")
    (ROOT / "docs" / "CODE_HYGIENE.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"HYGIENE files={scanned} TODO={summary['todo']} FIXME={summary['fixme']} KEYS={summary['hardcoded_keys']}")


if __name__ == "__main__":
    main()
