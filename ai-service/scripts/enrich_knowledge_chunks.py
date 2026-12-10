"""用 cn-math-taxonomy 开源题库与课标原文增强各学科知识卡片。

原先每个知识点只有 6 张由一句话描述派生的卡片（定义/标准/定位/方法/误区/例题），
语义检索时缺少真实题目与课标依据。本脚本把开源数据集里的：

- 每个知识点的 3–5 道真实题目（题干 + 答案 + 解析）→ `example` 卡片
- 知识点自带的诊断自查题 → `diagnostic` 卡片
- 知识点对齐的课程标准原文 → `curriculum` 卡片

追加到 `data/knowledge/subjects/<code>/chunks.json`，原始卡片备份到 `chunks.base.json`，
重复执行时从 base 重新生成，保证幂等。
"""
from __future__ import annotations

import argparse
import collections
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SUBJECTS_ROOT = PROJECT_ROOT / "data" / "knowledge" / "subjects"
SOURCES = PROJECT_ROOT / "data" / "knowledge" / "sources" / "cn-math-taxonomy"

DIFFICULTY_ORDER = {"basic": 0, "standard": 1, "medium": 2, "hard": 3, "advanced": 4}
MAX_EXAMPLES = 3
MAX_STANDARDS = 2
PROMPT_LIMIT = 420
TEXT_LIMIT = 420

SOURCE_EXAMPLE = "cn-math-taxonomy 题库（对齐人教版 / 统编版教材）"
SOURCE_DIAGNOSTIC = "cn-math-taxonomy 前置诊断题"
SOURCE_CURRICULUM = "国家课程标准原文（cn-math-taxonomy 整理）"


def clip(text: str, limit: int = TEXT_LIMIT) -> str:
    value = " ".join(str(text or "").split())
    return value if len(value) <= limit else value[: limit - 1] + "…"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def build_standard_index(raw: dict) -> dict[str, dict]:
    index: dict[str, dict] = {}
    for key, value in raw.items():
        if not isinstance(value, list):
            continue
        for item in value:
            if isinstance(item, dict) and item.get("id") and item.get("text"):
                index[str(item["id"])] = item
    return index


def build_topic_index(topics: list[dict]) -> dict[str, dict]:
    """同名知识点按年级就近取；名称唯一时直接命中。"""
    by_name: dict[str, list[dict]] = collections.defaultdict(list)
    for topic in topics:
        by_name[str(topic.get("name", "")).strip()].append(topic)
    return by_name


def pick_topic(candidates: list[dict] | None, point: dict) -> dict | None:
    if not candidates:
        return None
    if len(candidates) == 1:
        return candidates[0]
    grade = point.get("grade")
    if isinstance(grade, int):
        ranked = sorted(candidates, key=lambda t: abs((t.get("grade") or grade) - grade))
        return ranked[0]
    return candidates[0]


def question_chunks(topic: dict, questions: list[dict]) -> list[dict]:
    if not questions:
        return []
    ordered = sorted(
        questions,
        key=lambda q: (DIFFICULTY_ORDER.get(str(q.get("difficulty", "standard")), 1), str(q.get("id"))),
    )
    picked: list[dict] = []
    seen_difficulty: set[str] = set()
    for question in ordered:
        difficulty = str(question.get("difficulty", "standard"))
        if difficulty in seen_difficulty and len(picked) < MAX_EXAMPLES - 1:
            continue
        seen_difficulty.add(difficulty)
        picked.append(question)
        if len(picked) >= MAX_EXAMPLES:
            break

    chunks: list[dict] = []
    name = str(topic.get("name", ""))
    for question in picked:
        prompt = clip(question.get("prompt") or question.get("stem") or "", PROMPT_LIMIT)
        answer = clip(question.get("answer") or "", 200)
        explanation = clip(question.get("explanation") or question.get("analysis") or "", TEXT_LIMIT)
        if not prompt or not answer:
            continue
        content = f"「{name}」典型题（{question.get('difficulty', 'standard')}）：{prompt}"
        content += f" 参考答案：{answer}。"
        if explanation:
            content += f"解析：{explanation}"
        chunks.append({"type": "example", "content": content, "source": SOURCE_EXAMPLE})
    return chunks


def diagnostic_chunk(topic: dict, existing_texts: list[str]) -> list[dict]:
    question = topic.get("diagnostic_question") or {}
    prompt = clip(question.get("question") or "", 300)
    answer = clip(question.get("answer") or "", 160)
    if not prompt or not answer:
        return []
    # 诊断题常与题库第一题同题，避免同一道题在索引里出现两次
    if any(prompt in text for text in existing_texts):
        return []
    name = str(topic.get("name", ""))
    return [
        {
            "type": "diagnostic",
            "content": f"「{name}」前置自查：{prompt} 参考判断：{answer}（答不上来说明前置知识仍有缺口）",
            "source": SOURCE_DIAGNOSTIC,
        }
    ]


def curriculum_chunks(topic: dict, standards: dict[str, dict]) -> list[dict]:
    chunks: list[dict] = []
    for ref in (topic.get("standards") or [])[:MAX_STANDARDS]:
        item = standards.get(str(ref.get("id")))
        if not item:
            continue
        text = clip(item.get("text") or "", 360)
        if not text:
            continue
        domain = item.get("domain") or item.get("section") or ""
        prefix = f"课标要求（{domain}）：" if domain else "课标要求："
        chunks.append({"type": "curriculum", "content": f"「{topic.get('name', '')}」{prefix}{text}", "source": SOURCE_CURRICULUM})
    return chunks


def enrich_subject(code: str, subject: dict, topics_by_name: dict, questions_by_topic: dict,
                   standards: dict[str, dict], dry_run: bool) -> dict:
    chunks_path = SUBJECTS_ROOT / code / "chunks.json"
    base_path = SUBJECTS_ROOT / code / "chunks.base.json"
    taxonomy_path = SUBJECTS_ROOT / code / "taxonomy.json"
    if not chunks_path.exists():
        return {"code": code, "skipped": True}

    if base_path.exists():
        base_chunks = load_json(base_path)
    else:
        base_chunks = load_json(chunks_path)
        if not dry_run:
            base_path.write_text(json.dumps(base_chunks, ensure_ascii=False, indent=2), encoding="utf-8")

    points = load_json(taxonomy_path).get("points", [])
    point_by_code = {str(p.get("code")): p for p in points}

    merged: list[dict] = []
    matched = 0
    example_count = 0
    curriculum_count = 0
    diagnostic_count = 0

    for chunk in base_chunks:
        kp = point_by_code.get(str(chunk.get("kp_code")))
        topic = pick_topic(topics_by_name.get(str(kp.get("name", "")).strip()) if kp else None, kp or {})
        # 原先生成的 example 来自诊断题的简化版，命中真实题库后由新卡片替代
        if topic and chunk.get("type") == "example":
            continue
        merged.append(chunk)

    for point in points:
        topic = pick_topic(topics_by_name.get(str(point.get("name", "")).strip()), point)
        if not topic:
            continue
        matched += 1
        additions = question_chunks(topic, questions_by_topic.get(str(topic.get("id")), []))
        additions += diagnostic_chunk(topic, [item["content"] for item in additions])
        additions += curriculum_chunks(topic, standards)
        for item in additions:
            merged.append({"kp_code": point["code"], **item})
        example_count += sum(1 for item in additions if item["type"] == "example")
        diagnostic_count += sum(1 for item in additions if item["type"] == "diagnostic")
        curriculum_count += sum(1 for item in additions if item["type"] == "curriculum")

    renumbered = []
    for index, chunk in enumerate(merged, start=1):
        renumbered.append(
            {
                "chunk_code": f"{code.upper()}-{index:04d}",
                "kp_code": chunk["kp_code"],
                "type": chunk.get("type", "definition"),
                "content": chunk["content"],
                **({"source": chunk["source"]} if chunk.get("source") else {}),
            }
        )

    if not dry_run:
        chunks_path.write_text(json.dumps(renumbered, ensure_ascii=False, indent=2), encoding="utf-8")

    lengths = [len(item["content"]) for item in renumbered]
    return {
        "code": code,
        "points": len(points),
        "matched": matched,
        "chunks": len(renumbered),
        "examples": example_count,
        "diagnostics": diagnostic_count,
        "curriculum": curriculum_count,
        "avgLen": round(sum(lengths) / max(1, len(lengths)), 1),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--subject", default="", help="仅处理指定学科包")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    for name in ("topics.json", "questions.json", "cn-curriculum-standards.json"):
        if not (SOURCES / name).exists():
            raise SystemExit(f"缺少 {SOURCES / name}，请先运行 fetch_cn_taxonomy.py")

    topics = load_json(SOURCES / "topics.json")
    questions = load_json(SOURCES / "questions.json")
    standards = build_standard_index(load_json(SOURCES / "cn-curriculum-standards.json"))

    topics_by_name = build_topic_index(topics)
    questions_by_topic: dict[str, list[dict]] = collections.defaultdict(list)
    for question in questions:
        questions_by_topic[str(question.get("topicId"))].append(question)

    registry = load_json(SUBJECTS_ROOT / "registry.json")
    targets = [s for s in registry["subjects"] if not args.subject or s["code"] == args.subject]
    if not targets:
        raise SystemExit(f"未找到学科包：{args.subject}")

    totals = collections.Counter()
    print(f"{'subject':22}{'points':>7}{'match':>7}{'chunks':>8}{'exam':>7}{'diag':>6}{'curr':>6}{'avgLen':>8}")
    for subject in targets:
        stats = enrich_subject(
            subject["code"], subject, topics_by_name, questions_by_topic, standards, args.dry_run
        )
        if stats.get("skipped"):
            print(f"{subject['code']:22} skipped (no chunks.json)")
            continue
        print(
            f"{stats['code']:22}{stats['points']:>7}{stats['matched']:>7}{stats['chunks']:>8}"
            f"{stats['examples']:>7}{stats['diagnostics']:>6}{stats['curriculum']:>6}{stats['avgLen']:>8}"
        )
        for key in ("points", "matched", "chunks", "examples", "diagnostics", "curriculum"):
            totals[key] += stats[key]

    print(
        f"TOTAL points={totals['points']} matched={totals['matched']} chunks={totals['chunks']} "
        f"examples={totals['examples']} diagnostics={totals['diagnostics']} curriculum={totals['curriculum']}"
        + (" [dry-run]" if args.dry_run else "")
    )


if __name__ == "__main__":
    main()
