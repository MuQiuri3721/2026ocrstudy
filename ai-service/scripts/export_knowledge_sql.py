"""把 24 个学科包导出为数据库初始化 SQL。

生成：
1. deploy/seed_knowledge_full.sql：知识点、先修边、知识卡片全量入库；
2. 同步 deploy/init.sql 与 deploy/seed_demo.sql 中的 subject_config 24 行。

用法：python ai-service/scripts/export_knowledge_sql.py
"""
from __future__ import annotations

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SUBJECTS_ROOT = PROJECT_ROOT / "data" / "knowledge" / "subjects"
DEPLOY = PROJECT_ROOT / "deploy"
REGISTRY_PATH = SUBJECTS_ROOT / "registry.json"

STAGE_CODE = {
    "小学": "primary", "初中": "junior", "高中": "high", "大学": "university",
    "primary": "primary", "junior": "junior", "high": "high", "university": "university",
}
STAGE_CN = {"primary": "小学", "junior": "初中", "high": "高中", "university": "大学"}
BATCH = 500
UNIVERSITY_SUBJECTS = {
    "cs_408",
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
}
UNIVERSITY_LICENSE = "自建原创（依据公开教学大纲整理，未摘录教材原文）"


def sql(value) -> str:
    return "'" + str(value).replace("\\", "\\\\").replace("'", "''") + "'"


def subject_rows(subjects: list[dict], with_id: bool) -> list[str]:
    rows = []
    for index, subject in enumerate(subjects, start=1):
        code = subject["code"]
        name = subject["name"]
        stage = STAGE_CODE.get(subject.get("stage"), "high")
        category = "University" if code in UNIVERSITY_SUBJECTS else "K12"
        license_name = (
            "Apache-2.0（自建原创）" if code == "cs_408"
            else UNIVERSITY_LICENSE if code in UNIVERSITY_SUBJECTS
            else "CC BY-NC 4.0（cn-math-taxonomy）"
        )
        values = [
            sql(code), sql(name), sql(stage), sql(category),
            str(subject.get("kpCount", 0)), str(subject.get("chunkCount", 0)),
            str(subject.get("edgeCount", 0)), "1" if subject.get("hasMathFormula") else "0",
            sql(f"{name} · 全量知识包（{subject.get('kpCount', 0)} 知识点 / {subject.get('chunkCount', 0)} 卡片）"),
            sql(license_name), sql(f"/app/data/knowledge/subjects/{code}/index/faiss.index"),
            sql("v1"), sql("^[0-9]{1,2}[.、．]"), "1",
        ]
        if with_id:
            values.insert(0, str(index))
        rows.append("(" + ",".join(values) + ")")
    return rows


def init_block(subjects: list[dict]) -> str:
    return "\n".join([
        "INSERT INTO subject_config",
        "(subject_code, subject_name, stage, category, kp_count, chunk_count, edge_count,",
        " has_math_formula, description, source_license, index_path, prompt_version, question_regex, enabled)",
        "VALUES",
        ",\n".join(subject_rows(subjects, False)),
        "ON DUPLICATE KEY UPDATE",
        " subject_name = VALUES(subject_name), stage = VALUES(stage), category = VALUES(category),",
        " kp_count = VALUES(kp_count), chunk_count = VALUES(chunk_count), edge_count = VALUES(edge_count),",
        " has_math_formula = VALUES(has_math_formula), description = VALUES(description),",
        " source_license = VALUES(source_license), index_path = VALUES(index_path),",
        " prompt_version = VALUES(prompt_version), question_regex = VALUES(question_regex),",
        " enabled = VALUES(enabled);",
    ])


def seed_block(subjects: list[dict]) -> str:
    return "\n".join([
        "INSERT IGNORE INTO subject_config(id, subject_code, subject_name, stage, category, kp_count, chunk_count,",
        "                           edge_count, has_math_formula, description, source_license, index_path,",
        "                           prompt_version, question_regex, enabled)",
        "VALUES",
        ",\n".join(subject_rows(subjects, True)) + ";",
    ])


def insert_batches(table: str, columns: str, rows: list[str]) -> list[str]:
    return [
        f"INSERT IGNORE INTO {table}({columns}) VALUES\n" + ",\n".join(rows[start:start + BATCH]) + ";"
        for start in range(0, len(rows), BATCH)
    ]


def knowledge_sql(subjects: list[dict]) -> tuple[str, dict]:
    points, edges, chunks = [], [], []
    for subject in subjects:
        code = subject["code"]
        taxonomy = json.loads((SUBJECTS_ROOT / code / "taxonomy.json").read_text(encoding="utf-8"))
        stage = taxonomy.get("stage") or STAGE_CN.get(STAGE_CODE.get(subject.get("stage"), "high"), "高中")
        for point in taxonomy["points"]:
            kp_code = str(point["code"])
            points.append("(" + ",".join([
                sql(kp_code), sql(code), sql(stage), sql(str(point.get("name", ""))[:200]),
                sql(str(point.get("chapter", ""))[:200]),
                str(round(float(point.get("exam_weight") or 1.0), 2)),
            ]) + ")")
            prerequisites = list(point.get("prerequisites") or [])
            prerequisites += [
                item.get("kp_code") for item in point.get("cross_stage_prerequisites") or []
                if item.get("kp_code")
            ]
            for prerequisite in dict.fromkeys(prerequisites):
                edges.append("(" + ",".join([sql(prerequisite), sql(kp_code), sql("hard")]) + ")")
        for chunk in json.loads((SUBJECTS_ROOT / code / "chunks.json").read_text(encoding="utf-8")):
            chunks.append("(" + ",".join([
                sql(chunk["chunk_code"]), sql(chunk["kp_code"]), sql(chunk["content"]),
                sql(chunk.get("type", "definition")), sql(chunk.get("source") or code),
            ]) + ")")

    lines = [
        "-- 知阅启思 全量知识图谱（按 registry 动态导出全部学科包）",
        "-- 由 ai-service/scripts/export_knowledge_sql.py 自动生成，请勿手工编辑",
        "SET NAMES utf8mb4;",
        "",
    ]
    lines += insert_batches("knowledge_point", "code, subject, stage, name, chapter, exam_weight", points)
    lines.append("")
    lines += insert_batches("kp_dependency", "prerequisite_id, topic_id, edge_type", edges)
    lines.append("")
    lines += insert_batches("kp_chunk", "chunk_code, kp_code, content, chunk_type, source", chunks)
    lines.append("")
    return "\n".join(lines), {"points": len(points), "edges": len(edges), "chunks": len(chunks)}


def replace_subject_blocks(subjects: list[dict]) -> None:
    init_path = DEPLOY / "init.sql"
    init_text = init_path.read_text(encoding="utf-8")
    start = init_text.index("INSERT INTO subject_config")
    tail = "enabled = VALUES(enabled);"
    end = init_text.index(tail, start) + len(tail)
    init_path.write_text(init_text[:start] + init_block(subjects) + init_text[end:], encoding="utf-8")

    seed_path = DEPLOY / "seed_demo.sql"
    seed_text = seed_path.read_text(encoding="utf-8")
    start = seed_text.index("INSERT IGNORE INTO subject_config")
    next_index = seed_text.index("INSERT IGNORE INTO knowledge_point", start)
    seed_path.write_text(
        seed_text[:start] + seed_block(subjects) + "\n\n" + seed_text[next_index:],
        encoding="utf-8",
    )


def main() -> None:
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    subjects = registry["subjects"]
    content, stats = knowledge_sql(subjects)
    target = DEPLOY / "seed_knowledge_full.sql"
    target.write_text(content, encoding="utf-8")
    replace_subject_blocks(subjects)
    print(
        f"EXPORTED subjects={len(subjects)} points={stats['points']} "
        f"edges={stats['edges']} chunks={stats['chunks']} sql={target} "
        f"size={target.stat().st_size / 1024 / 1024:.2f}MB"
    )


if __name__ == "__main__":
    main()
