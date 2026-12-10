"""把 cn-math-taxonomy 或内置种子转换为统一知识点 JSON。

支持单学科兼容模式，以及 --multi-subject / --all-k12 多学科分片导出。
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SEED = PROJECT_ROOT / "data" / "knowledge" / "math_taxonomy.json"
SUBJECTS_ROOT = PROJECT_ROOT / "data" / "knowledge" / "subjects"
CS408_SCRIPT = Path(__file__).resolve().parent / "generate_cs408_taxonomy.py"

SUBJECT_NAMES = {
    "math": "数学",
    "chinese": "语文",
    "english": "英语",
    "physics": "物理",
    "chemistry": "化学",
    "biology": "生物",
    "geography": "地理",
    "history": "历史",
    "morality": "道德与法治",
    "politics": "思想政治",
    "science": "科学",
}

DEMO_PACKS = (
    {"code": "math_high", "name": "高中数学", "subject": "math", "stage": "high",
     "category": "K12", "formula": True},
    {"code": "math_junior", "name": "初中数学", "subject": "math", "stage": "junior",
     "category": "K12", "formula": True},
    {"code": "physics_high", "name": "高中物理", "subject": "physics", "stage": "high",
     "category": "K12", "formula": True},
    {"code": "chemistry_high", "name": "高中化学", "subject": "chemistry", "stage": "high",
     "category": "K12", "formula": True},
    {"code": "english_high", "name": "高中英语", "subject": "english", "stage": "high",
     "category": "K12", "formula": False},
    {"code": "chinese_high", "name": "高中语文", "subject": "chinese", "stage": "high",
     "category": "K12", "formula": False},
)

STAGE_NAMES = {"primary": "小学", "junior": "初中", "high": "高中"}


def normalize_subject(topic: dict) -> str:
    subject = topic.get("subject")
    if subject in (None, "math"):
        return "math"
    return str(subject)


def stage_code(grade: int | None) -> str:
    if not isinstance(grade, int):
        return "unknown"
    if grade >= 10:
        return "high"
    if grade >= 7:
        return "junior"
    return "primary"


def load_source(source_dir: Path) -> tuple[list[dict], list[dict]]:
    topics_path = source_dir / "data" / "topics.json"
    deps_path = source_dir / "data" / "dependencies.json"
    if not topics_path.exists():
        raise SystemExit(f"未找到 {topics_path}")
    topics = json.loads(topics_path.read_text(encoding="utf-8"))
    dependencies = json.loads(deps_path.read_text(encoding="utf-8")) if deps_path.exists() else []
    return topics, dependencies


def dependency_map(dependencies: list[dict]) -> dict[str, list[str]]:
    prerequisites: dict[str, list[str]] = {}
    for edge in dependencies:
        prerequisites.setdefault(str(edge["topicId"]), []).append(str(edge["prerequisiteId"]))
    return prerequisites


def convert_cn_math(source_dir: Path) -> dict:
    """保留原有单学科行为：只导出高中数学 271 点。"""
    topics, dependencies = load_source(source_dir)
    prerequisites = dependency_map(dependencies)
    selected = [
        topic for topic in topics
        if normalize_subject(topic) == "math"
        and isinstance(topic.get("grade"), int)
        and topic["grade"] >= 10
    ]
    if not selected:
        raise SystemExit("未筛选到高中数学知识点")
    selected_ids = {str(topic["id"]) for topic in selected}
    points = [
        build_point(topic, prerequisites.get(str(topic["id"]), []), selected_ids)
        for topic in selected
    ]
    return {
        "subject": "math_high",
        "version": "cn-math-taxonomy-v2026.11.27",
        "source": str(source_dir),
        "points": points,
    }


def build_point(topic: dict, prerequisite_ids: list[str], selected_ids: set[str],
                cross_stage: dict[str, str] | None = None) -> dict:
    standards = topic.get("standards") or []
    internal = [code for code in prerequisite_ids if code in selected_ids]
    point = {
        "code": str(topic["id"]),
        "name": str(topic.get("name", "")),
        "module": str(topic.get("domain") or topic.get("chapter") or ""),
        "stage": STAGE_NAMES.get(stage_code(topic.get("grade")), "其他"),
        "grade": topic.get("grade"),
        "chapter": str(topic.get("chapter", "")),
        "curriculum_ref": ";".join(str(item.get("id", "")) for item in standards[:3]),
        "exam_weight": round(min(1.5, 1.0 + 0.1 * len(standards)), 2),
        "prerequisites": internal,
        "description": str(topic.get("description", "")),
        "mastery_criteria": topic.get("mastery_criteria") or [],
        "diagnostic_question": topic.get("diagnostic_question") or {},
        "root_reason": str(topic.get("root_reason", "")),
    }
    if cross_stage:
        cross = [
            {"subject_code": cross_stage[code], "kp_code": code}
            for code in prerequisite_ids
            if code not in selected_ids and code in cross_stage
        ]
        if cross:
            point["cross_stage_prerequisites"] = cross
    return point


def _pack_meta(code: str, name: str, stage: str, category: str, formula: bool,
               description: str) -> dict:
    return {
        "code": code,
        "name": name,
        "stage": stage,
        "category": category,
        "hasMathFormula": formula,
        "description": description,
        "sourceLicense": "CC BY-NC 4.0（cn-math-taxonomy，比赛阶段署名使用）",
    }


def _registry_entry(meta: dict, points: list[dict], output_root: Path) -> dict:
    edges = sum(len(point.get("prerequisites", [])) for point in points)
    edges += sum(len(point.get("cross_stage_prerequisites", [])) for point in points)
    entry = dict(meta)
    entry.update(
        {
            "kpCount": len(points),
            "edgeCount": edges,
            "taxonomyPath": f"subjects/{meta['code']}/taxonomy.json",
            "chunksPath": f"subjects/{meta['code']}/chunks.json",
            "indexPath": f"subjects/{meta['code']}/index/faiss.index",
        }
    )
    return entry


def export_pack(topics: list[dict], prerequisites: dict[str, list[str]], meta: dict,
                output_root: Path, selector, cross_stage: dict[str, str] | None = None) -> dict:
    selected = [topic for topic in topics if selector(topic)]
    if not selected:
        raise SystemExit(f"{meta['code']} 未筛选到知识点")
    selected_ids = {str(topic["id"]) for topic in selected}
    points = [
        build_point(topic, prerequisites.get(str(topic["id"]), []), selected_ids, cross_stage)
        for topic in selected
    ]
    taxonomy = {
        "subject": meta["code"],
        "version": "cn-math-taxonomy-v2026.11.27",
        "source": "cn-math",
        "stage": meta["stage"],
        "category": meta["category"],
        "sourceLicense": meta["sourceLicense"],
        "points": points,
    }
    target = output_root / meta["code"] / "taxonomy.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(taxonomy, ensure_ascii=False, indent=2), encoding="utf-8")
    return _registry_entry(meta, points, output_root)


def cross_stage_math_map(topics: list[dict]) -> dict[str, str]:
    """高中数学点若先修指向初中数学，记录可跨学段引用。"""
    mapping: dict[str, str] = {}
    for topic in topics:
        if normalize_subject(topic) != "math":
            continue
        grade = topic.get("grade")
        if isinstance(grade, int) and 7 <= grade <= 9:
            mapping[str(topic["id"])] = "math_junior"
    return mapping


def describe(code: str, name: str, stage: str, count: int) -> str:
    return f"{name}（{STAGE_NAMES.get(stage, stage)}）共 {count} 个知识点，支持先修图与分片检索。"


def export_cs408(output_root: Path) -> dict:
    import importlib.util

    spec = importlib.util.spec_from_file_location("generate_cs408_taxonomy", CS408_SCRIPT)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    taxonomy = module.build_taxonomy()
    target = output_root / "cs_408" / "taxonomy.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(taxonomy, ensure_ascii=False, indent=2), encoding="utf-8")
    meta = {
        "code": "cs_408",
        "name": "计算机专业基础 408",
        "stage": "大学",
        "category": "University",
        "hasMathFormula": True,
        "description": "数据结构、计算机组成原理、操作系统、计算机网络四科原创核心考点，含跨科先修边。",
        "sourceLicense": "Apache-2.0（自建原创）",
    }
    return _registry_entry(meta, taxonomy["points"], output_root)


def write_registry(entries: list[dict], output_root: Path, mode: str, source: str) -> None:
    total = sum(entry["kpCount"] for entry in entries)
    registry = {
        "version": "multi-subject-v1",
        "mode": mode,
        "source": source,
        "totalKnowledgePoints": total,
        "subjects": sorted(entries, key=lambda item: item["code"]),
    }
    target = output_root / "registry.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(registry, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"REGISTRY subjects={len(entries)} total_points={total} -> {target}")


def export_demo_packs(source_dir: Path) -> None:
    topics, dependencies = load_source(source_dir)
    prerequisites = dependency_map(dependencies)
    math_cross = cross_stage_math_map(topics)
    entries = []
    for pack in DEMO_PACKS:
        subject, stage = pack["subject"], pack["stage"]
        selector = lambda topic, s=subject, st=stage: (
            normalize_subject(topic) == s and stage_code(topic.get("grade")) == st
        )
        count = sum(1 for topic in topics if selector(topic))
        meta = _pack_meta(pack["code"], pack["name"], stage, pack["category"],
                          pack["formula"], describe(pack["code"], pack["name"], stage, count))
        cross = math_cross if pack["code"] == "math_high" else None
        entry = export_pack(topics, prerequisites, meta, SUBJECTS_ROOT, selector, cross)
        entries.append(entry)
        print(f"EXPORTED {pack['code']} points={entry['kpCount']} edges={entry['edgeCount']}")
    cs_entry = export_cs408(SUBJECTS_ROOT)
    entries.append(cs_entry)
    print(f"EXPORTED cs_408 points={cs_entry['kpCount']} edges={cs_entry['edgeCount']}")
    write_registry(entries, SUBJECTS_ROOT, "demo", str(source_dir))


def export_all_k12(source_dir: Path) -> None:
    topics, dependencies = load_source(source_dir)
    prerequisites = dependency_map(dependencies)
    entries = []
    for subject in SUBJECT_NAMES:
        for stage in ("primary", "junior", "high"):
            code = f"{subject}_{stage}"
            selector = lambda topic, s=subject, st=stage: (
                normalize_subject(topic) == s and stage_code(topic.get("grade")) == st
            )
            count = sum(1 for topic in topics if selector(topic))
            if count == 0:
                continue
            name = f"{STAGE_NAMES[stage]}{SUBJECT_NAMES[subject]}"
            meta = _pack_meta(code, name, stage, "K12", subject in {"math", "physics", "chemistry"},
                              describe(code, name, stage, count))
            cross = cross_stage_math_map(topics) if code == "math_high" else None
            entry = export_pack(topics, prerequisites, meta, SUBJECTS_ROOT, selector, cross)
            entries.append(entry)
            print(f"EXPORTED {code} points={entry['kpCount']} edges={entry['edgeCount']}")
    cs_entry = export_cs408(SUBJECTS_ROOT)
    entries.append(cs_entry)
    write_registry(entries, SUBJECTS_ROOT, "all_k12", str(source_dir))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", help="cn-math-taxonomy 仓库根目录")
    parser.add_argument("--output", default=str(SEED))
    parser.add_argument("--min-points", type=int, default=0)
    parser.add_argument("--multi-subject", action="store_true", help="导出 6 个 K12 示范包 + cs_408")
    parser.add_argument("--all-k12", action="store_true", help="导出全部 K12 学科×学段")
    args = parser.parse_args()

    if args.multi_subject or args.all_k12:
        if not args.source:
            raise SystemExit("多学科导出必须提供 --source")
        source = Path(args.source)
        if args.all_k12:
            export_all_k12(source)
        else:
            export_demo_packs(source)
        return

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
