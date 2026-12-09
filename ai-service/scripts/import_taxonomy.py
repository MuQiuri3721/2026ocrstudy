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

    # cn-math-taxonomy 中数学 topic 不带 subject 字段，用年级 >=10 界定高中（含拓展模块）
    selected = [
        topic for topic in topics
        if topic.get("subject") in (None, "math")
        and isinstance(topic.get("grade"), int)
        and topic["grade"] >= 10
    ]
    if not selected:
        raise SystemExit("未筛选到高中数学知识点")

    selected_ids = {str(topic["id"]) for topic in selected}
    points = []
    for topic in selected:
        standards = topic.get("standards") or []
        points.append(
            {
                "code": str(topic["id"]),
                "name": str(topic.get("name", "")),
                "module": str(topic.get("domain") or topic.get("chapter") or ""),
                "stage": "高中",
                "grade": topic.get("grade"),
                "chapter": str(topic.get("chapter", "")),
                "curriculum_ref": ";".join(str(item.get("id", "")) for item in standards[:3]),
                "exam_weight": round(min(1.5, 1.0 + 0.1 * len(standards)), 2),
                # 只保留高中集合内部的先修边，避免图谱出现悬空节点
                "prerequisites": [pre for pre in prerequisites.get(str(topic["id"]), []) if pre in selected_ids],
                "description": str(topic.get("description", "")),
                "mastery_criteria": topic.get("mastery_criteria") or [],
                "diagnostic_question": topic.get("diagnostic_question") or {},
                "root_reason": str(topic.get("root_reason", "")),
            }
        )

    return {
        "subject": "math_high",
        "version": "cn-math-taxonomy-v2026.11.27",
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
