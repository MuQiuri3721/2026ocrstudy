"""基于知识点种子离线生成知识卡片，保证每个知识点至少 4 张、整体 1200+。"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TAXONOMY = PROJECT_ROOT / "data" / "knowledge" / "math_taxonomy.json"
DEFAULT_OUTPUT = PROJECT_ROOT / "data" / "knowledge" / "chunks.json"
SUBJECTS_ROOT = PROJECT_ROOT / "data" / "knowledge" / "subjects"


def build_cards(point: dict) -> list[dict]:
    name = point["name"]
    module = point.get("module") or "高中数学"
    chapter = point.get("chapter") or module
    description = point.get("description") or f"{name}是{module}模块的核心概念。"
    criteria = point.get("mastery_criteria") or [f"理解并能应用{name}解决基础问题。"]
    question = (point.get("diagnostic_question") or {}).get("question")
    answer = (point.get("diagnostic_question") or {}).get("answer")

    cards = [
        {"content": f"{name}：{description}", "type": "definition"},
        {"content": f"{name}的掌握标准：" + "；".join(str(item) for item in criteria[:4]), "type": "criteria"},
        {"content": f"{name}属于{module}模块，位于「{chapter}」。学习时先确认前置知识，再进入本知识点的典型题型。", "type": "context"},
        {"content": f"{name}的解题通法：先识别题型与已知条件，再选择对应公式或定理，分步推导并检验结果是否符合题意。", "type": "method"},
        {"content": point.get("root_reason") or f"{name}的易错点：注意定义域、符号与等号成立条件，变形前先确认前提。", "type": "pitfall"},
    ]
    if question and answer:
        cards.append({"content": f"{name}例题：{question} 参考答案：{answer}", "type": "example"})
    else:
        cards.append(
            {
                "content": f"{name}的典型应用示例：结合{module}中的基础场景，说明何时使用{name}，并检验结果是否符合题意。",
                "type": "example",
            }
        )
    return cards


def generate_subject(taxonomy_path: Path, output_path: Path, code: str) -> dict:
    taxonomy = json.loads(taxonomy_path.read_text(encoding="utf-8"))
    points = taxonomy.get("points", [])
    if not points:
        raise SystemExit(f"{code} 知识点为空")
    chunks = []
    index = 1
    for point in points:
        for card in build_cards(point):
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
    for subject in registry["subjects"]:
        code = subject["code"]
        stats = generate_subject(
            SUBJECTS_ROOT / code / "taxonomy.json",
            SUBJECTS_ROOT / code / "chunks.json",
            code,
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
