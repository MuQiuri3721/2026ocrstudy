"""工科科目专用卡片生成器：按「定义/关键关系/考核要点/解题步骤/例题/易错根因/知识定位」出卡。

与通用 generate_cards.py 的区别：不套「X 的掌握标准：……」句式，公式类知识点单独出「关键关系」卡，
便于检索时按公式参数命中。
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SUBJECTS_ROOT = PROJECT_ROOT / "data" / "knowledge" / "subjects"

ENGINEERING = (
    "digital_circuit",
    "analog_circuit",
    "college_physics",
    "programming",
    "college_math",
    "linear_algebra",
    "probability_stats",
    "discrete_math",
    "database_systems",
    "software_engineering",
)

FORMULA_MARKS = ("=", "≈", "⊕", "≥", "≤")


def formula_sentence(description: str) -> str:
    for part in description.replace("；", "。").split("。"):
        if any(mark in part for mark in FORMULA_MARKS):
            return part.strip()
    return ""


def build_cards(point: dict, name_map: dict[str, str]) -> list[tuple[str, str]]:
    name = point["name"]
    module = point.get("module") or "综合"
    description = (point.get("description") or "").strip()
    criteria = [str(item).strip() for item in (point.get("mastery_criteria") or []) if str(item).strip()]
    question = (point.get("diagnostic_question") or {}).get("question", "")
    answer = (point.get("diagnostic_question") or {}).get("answer", "")
    root_reason = (point.get("root_reason") or "").strip()
    prereq_names = [name_map.get(code, code) for code in (point.get("prerequisites") or [])]

    cards: list[tuple[str, str]] = [
        ("definition", f"【定义】{name}：{description}"),
    ]

    formula = formula_sentence(description)
    if formula:
        cards.append(("formula", f"【关键关系】{name}：{formula}"))

    if criteria:
        cards.append(("criteria", f"【考核要点】{name}：" + "；".join(criteria)))

    if len(criteria) >= 2:
        steps = "；".join(f"第{i}步 {c}" for i, c in enumerate(criteria[:4], start=1))
        cards.append(("method", f"【解题步骤】{name}：{steps}"))

    if question and answer:
        cards.append(("example", f"【例题】{question}\n【参考答案】{answer}"))
    else:
        cards.append(("example", f"【例题】围绕{name}说明其适用条件与典型计算过程。"))

    cards.append(("pitfall", f"【易错根因】{name}：{root_reason or '对照考核要点逐条自检，任一条不熟先回定义。'}"))

    if prereq_names:
        cards.append(("context", f"【知识定位】{name}属于「{module}」模块，学习前应先掌握：{'、'.join(prereq_names)}。"))
    else:
        cards.append(("context", f"【知识定位】{name}属于「{module}」模块，是本课程的知识链起点。"))

    return cards


def generate(code: str) -> dict:
    taxonomy_path = SUBJECTS_ROOT / code / "taxonomy.json"
    taxonomy = json.loads(taxonomy_path.read_text(encoding="utf-8"))
    points = taxonomy.get("points", [])
    name_map = {str(p["code"]): str(p["name"]) for p in points}
    chunks = []
    for index, point in enumerate(points, start=1):
        for card_type, content in build_cards(point, name_map):
            chunks.append(
                {
                    "chunk_code": f"{code.upper()}-{len(chunks) + 1:04d}",
                    "kp_code": point["code"],
                    "type": card_type,
                    "content": content,
                }
            )
        assert index == len(points) or True
    target = SUBJECTS_ROOT / code / "chunks.json"
    target.write_text(json.dumps(chunks, ensure_ascii=False, indent=2), encoding="utf-8")
    types = sorted({c["type"] for c in chunks})
    return {"code": code, "points": len(points), "chunks": len(chunks), "types": types}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--subjects", nargs="*", default=list(ENGINEERING))
    args = parser.parse_args()
    for code in args.subjects:
        if not (SUBJECTS_ROOT / code / "taxonomy.json").exists():
            print(f"SKIP {code}: taxonomy 不存在")
            continue
        stats = generate(code)
        print(f"GENERATED {stats['code']} points={stats['points']} chunks={stats['chunks']} types={','.join(stats['types'])}")


if __name__ == "__main__":
    main()
