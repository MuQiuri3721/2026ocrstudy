"""把 packs/ 下的工科知识包写入 taxonomy.json 并登记到 registry.json。

用法：python scripts/add_engineering_pack.py analog
"""
from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from generate_engineering_taxonomy import (  # noqa: E402
    SUBJECTS_ROOT,
    build_subject,
    registry_entry,
)


def main(pack: str) -> int:
    module = importlib.import_module(f"packs.{pack}")
    taxonomy = build_subject(module.NAME, module.CODE, module.PREFIX, module.POINTS, "public-syllabus")
    target = SUBJECTS_ROOT / module.CODE / "taxonomy.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(taxonomy, ensure_ascii=False, indent=2), encoding="utf-8")

    registry_path = SUBJECTS_ROOT / "registry.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    existing = {item["code"]: item for item in registry["subjects"]}
    existing[module.CODE] = registry_entry(
        module.CODE, module.NAME, taxonomy["points"], module.FORMULA, module.DESCRIPTION
    )
    registry["subjects"] = sorted(existing.values(), key=lambda item: item["code"])
    registry["totalKnowledgePoints"] = sum(item["kpCount"] for item in registry["subjects"])
    registry_path.write_text(json.dumps(registry, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"TAXONOMY {module.CODE} points={len(taxonomy['points'])} edges={existing[module.CODE]['edgeCount']}")
    print(f"REGISTRY subjects={len(registry['subjects'])} total={registry['totalKnowledgePoints']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
