"""下载并校验 cn-math-taxonomy 开源课程知识图谱数据。

数据来源：https://github.com/xiaoyang111222/cn-math-taxonomy
许可：CC BY-NC 4.0（比赛/教学场景署名使用）

只下载增强知识卡片需要的四个文件，落到 data/knowledge/sources/cn-math-taxonomy/，
并写入 manifest.json（URL、字节数、sha256、抓取时间），保证后续可复现与审计。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEST = PROJECT_ROOT / "data" / "knowledge" / "sources" / "cn-math-taxonomy"
RAW_BASE = "https://raw.githubusercontent.com/xiaoyang111222/cn-math-taxonomy"
FILES = (
    "topics.json",
    "dependencies.json",
    "questions.json",
    "cn-curriculum-standards.json",
)


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def download(name: str, ref: str, force: bool) -> dict:
    target = DEST / name
    url = f"{RAW_BASE}/{ref}/data/{name}"
    if target.exists() and not force:
        print(f"SKIP  {name} (already exists, {target.stat().st_size / 1024 / 1024:.2f}MB)")
    else:
        print(f"FETCH {url}")
        with urllib.request.urlopen(url, timeout=120) as response:
            target.write_bytes(response.read())
        print(f"SAVED {name} {target.stat().st_size / 1024 / 1024:.2f}MB")
    return {
        "url": url,
        "bytes": target.stat().st_size,
        "sha256": sha256_of(target),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ref", default="main", help="分支、tag 或 commit sha（建议锁定 commit）")
    parser.add_argument("--force", action="store_true", help="强制重新下载")
    args = parser.parse_args()

    DEST.mkdir(parents=True, exist_ok=True)
    files = {name: download(name, args.ref, args.force) for name in FILES}
    manifest = {
        "dataset": "cn-math-taxonomy",
        "repo": "https://github.com/xiaoyang111222/cn-math-taxonomy",
        "ref": args.ref,
        "license": "CC BY-NC 4.0",
        "retrieved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "files": files,
    }
    (DEST / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"MANIFEST {DEST / 'manifest.json'}")


if __name__ == "__main__":
    main()
