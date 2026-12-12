"""给所有 httpx.Client 加 trust_env=False，避免系统代理变量破坏外呼。

Windows 上常见 NO_PROXY 含 "[::1]" 这类非法条目，httpx 解析端口时抛
InvalidURL: Invalid port: ':1]'，表现为「LLM/OCR 全部失败、归因全部拒答」。
"""
from __future__ import annotations

import re
from pathlib import Path

APP = Path(r"C:\Users\Cypress\2026ocrstudy\ocrstudy\ai-service\app")

PATTERNS = [
    ("client_kwargs[\"timeout\"] = timeout", "client_kwargs[\"timeout\"] = timeout\n        client_kwargs.setdefault(\"trust_env\", False)"),
]

def patch_file(path: Path) -> bool:
    text = path.read_text(encoding="utf-8")
    original = text

    # 形如 with httpx.Client(timeout=timeout) as client: → 补 trust_env=False
    text = re.sub(
        r"httpx\.Client\((timeout=[^)]+)\)",
        r"httpx.Client(\1, trust_env=False)",
        text,
    )
    if "client_kwargs" in text and "trust_env" not in text:
        text = text.replace(
            "client_kwargs: dict = {\"timeout\": self.timeout}",
            "client_kwargs: dict = {\"timeout\": self.timeout, \"trust_env\": False}",
        )
        text = text.replace(
            "client_kwargs = {\"timeout\": timeout}",
            "client_kwargs = {\"timeout\": timeout, \"trust_env\": False}",
        )
        text = text.replace(
            "client_kwargs: dict = {\"timeout\": self.timeout}\n",
            "client_kwargs: dict = {\"timeout\": self.timeout, \"trust_env\": False}\n",
        )
    if text != original:
        path.write_text(text, encoding="utf-8")
        return True
    return False


def main() -> None:
    changed = []
    for path in APP.rglob("*.py"):
        if patch_file(path):
            changed.append(path.name)
    print("patched:", sorted(set(changed)))


if __name__ == "__main__":
    main()
