"""基于知识点种子离线生成知识卡片，保证每个知识点至少 4 张、整体 1200+。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TAXONOMY = PROJECT_ROOT / "data" / "knowledge" / "math_taxonomy.json"
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "knowledge" / "chunks.json"
SUBJECTS_ROOT = PROJECT_ROOT / "data" / "knowledge" / "subjects"


def build_cards(point: dict, name_map: dict[str, str] | None = None) -> list[dict]:
    name = point["name"]
    module = point.get("module") or "综合"
    chapter = point.get("chapter") or module
    description = point.get("description") or f"{name}是{module}模块的核心概念。"
    criteria = [str(item) for item in (point.get("mastery_criteria") or []) if str(item).strip()]
    if not criteria:
        criteria = [f"能准确复述{name}的定义", f"能在基础题中应用{name}"]
    question = (point.get("diagnostic_question") or {}).get("question")
    answer = (point.get("diagnostic_question") or {}).get("answer")
    root_reason = str(point.get("root_reason") or "").strip()
    names = name_map or {}
    prerequisites = [
        names.get(str(code), str(code)) for code in (point.get("prerequisites") or [])
    ]

    if prerequisites:
        context = (
            f"{name}属于{module}模块，位于「{chapter}」。"
            f"学习前建议先掌握：{'、'.join(prerequisites)}；再进入{name}的典型题型。"
        )
    else:
        context = f"{name}属于{module}模块，位于「{chapter}」，是本知识链的入门起点。"

    method = f"{name}的掌握路径：" + "；".join(
        f"{index}. {item}" for index, item in enumerate(criteria[:4], start=1)
    )

    if root_reason:
        pitfall = f"{name}的易错根因：{root_reason}"
    else:
        pitfall = (
            f"{name}的易错点自检：对照掌握标准逐条核对——"
            + "；".join(criteria[:3])
            + "。任一条不成立，先回到定义与前置知识，再做题。"
        )

    cards = [
        {"content": f"{name}：{description}", "type": "definition"},
        {"content": f"{name}的掌握标准：" + "；".join(criteria[:4]), "type": "criteria"},
        {"content": context, "type": "context"},
        {"content": method, "type": "method"},
        {"content": pitfall, "type": "pitfall"},
    ]
    if question and answer:
        cards.append({"content": f"{name}例题：{question} 参考答案：{answer}", "type": "example"})
    else:
        cards.append(
            {
                "content": (
                    f"{name}的典型应用：在{module}问题中先判断是否满足{name}的适用条件，"
                    "再按掌握标准分步求解并检验结果是否符合题意。"
                ),
                "type": "example",
            }
        )
    return cards


def build_name_map(taxonomy_paths: list[Path]) -> dict[str, str]:
    names: dict[str, str] = {}
    for path in taxonomy_paths:
        if not path.exists():
            continue
        taxonomy = json.loads(path.read_text(encoding="utf-8"))
        for point in taxonomy.get("points", []):
            names[str(point.get("code"))] = str(point.get("name") or point.get("code"))
    return names


def generate_subject(taxonomy_path: Path, output_path: Path, code: str,
                     name_map: dict[str, str] | None = None) -> dict:
    taxonomy = json.loads(taxonomy_path.read_text(encoding="utf-8"))
    points = taxonomy.get("points", [])
    if not points:
        raise SystemExit(f"{code} 知识点为空")
    names = name_map or {str(point.get("code")): str(point.get("name")) for point in points}
    chunks = []
    index = 1
    for point in points:
        for card in build_cards(point, names):
            chunks.append(
                {
                    "chunk_code": f"{code.upper()}-{index:04d}",
                    "kp_code": point["code"],
                    "type": card["type"],
                    "content": card["content"],
                }
            )
            index += 1
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(chunks, ensure_ascii=False, indent=2), encoding="utf-8")
    types = sorted({chunk["type"] for chunk in chunks})
    return {"code": code, "points": len(points), "chunks": len(chunks), "types": types}


def generate_multi_subject() -> None:
    registry = json.loads((SUBJECTS_ROOT / "registry.json").read_text(encoding="utf-8"))
    taxonomy_paths = [
        SUBJECTS_ROOT / subject["code"] / "taxonomy.json" for subject in registry["subjects"]
    ]
    name_map = build_name_map(taxonomy_paths)
    for subject in registry["subjects"]:
        code = subject["code"]
        stats = generate_subject(
            SUBJECTS_ROOT / code / "taxonomy.json",
            SUBJECTS_ROOT / code / "chunks.json",
            code,
            name_map,
        )
        print(
            f"GENERATED {code} points={stats['points']} chunks={stats['chunks']} "
            f"types={','.join(stats['types'])}"
        )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--taxonomy", default=str(DEFAULT_TAXONOMY))
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT))
    parser.add_argument("--multi-subject", action="store_true", help="按 registry 生成各学科分片卡片")
    args = parser.parse_args()

    if args.multi_subject:
        generate_multi_subject()
        return

    taxonomy = json.loads(Path(args.taxonomy).read_text(encoding="utf-8"))
    points = taxonomy.get("points", [])
    if not points:
        raise SystemExit("知识点为空，无法生成卡片")

    chunks = []
    index = 1
    for point in points:
        for card in build_cards(point):
            chunks.append(
                {
                    "chunk_code": f"CHK-{index:04d}",
                    "kp_code": point["code"],
                    "type": card["type"],
                    "content": card["content"],
                }
            )
            index += 1

    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.output).write_text(json.dumps(chunks, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"GENERATED points={len(points)} chunks={len(chunks)} -> {args.output}")


if __name__ == "__main__":
    main()
