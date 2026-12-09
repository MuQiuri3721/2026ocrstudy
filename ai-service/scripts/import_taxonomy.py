"""把 cn-math-taxonomy 或内置种子转换为统一知识点 JSON。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

SEED = Path(__file__).resolve().parents[2] / "data" / "knowledge" / "math_taxonomy.json"


def convert_cn_math(source_dir: Path) -> dict:
    topics_path = source_dir / "data" / "topics.json"
    deps_path = source_dir / "data" / "dependencies.json"
    if not topics_path.exists():
        raise SystemExit(f"未找到 {topics_path}")

    topics = json.loads(topics_path.read_text(encoding="utf-8"))
    dependencies = json.loads(deps_path.read_text(encoding="utf-8")) if deps_path.exists() else []

    prerequisites: dict[str, list[str]] = {}
    for edge in dependencies:
        prerequisites.setdefault(str(edge["topicId"]), []).append(str(edge["prerequisiteId"]))

    math_topics = [t for t in topics if "math" in str(t.get("subject", "")).lower()]
    selected = math_topics or topics

    points = [
        {
            "code": str(topic["id"]),
            "name": str(topic.get("name", "")),
            "module": str(topic.get("chapter") or topic.get("stage") or ""),
            "stage": str(topic.get("stage", "")),
            "exam_weight": float(topic.get("examWeight", 1.0)),
            "prerequisites": prerequisites.get(str(topic["id"]), []),
        }
        for topic in selected
    ]
    return {
        "subject": "math_high",
        "version": "cn-math-taxonomy",
        "source": str(source_dir),
        "points": points,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", help="cn-math-taxonomy 仓库根目录")
    parser.add_argument("--output", default=str(SEED))
    parser.add_argument("--min-points", type=int, default=0)
    args = parser.parse_args()

    data = convert_cn_math(Path(args.source)) if args.source else json.loads(SEED.read_text(encoding="utf-8"))
    count = len(data.get("points", []))
    if count < args.min_points:
        raise SystemExit(f"知识点数量不足：{count} < {args.min_points}")
    if args.min_points and count < 271:
        print(f"WARN: 当前 {count} 个知识点，未覆盖完整 271 点")

    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"IMPORTED {count} knowledge points -> {args.output}")


if __name__ == "__main__":
    main()
