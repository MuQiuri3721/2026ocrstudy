"""收集已安装 Python 依赖的许可证文本，生成 docs/licenses 归档与索引。"""
from __future__ import annotations

import importlib.metadata as meta
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "docs" / "licenses"
PACKAGES = [
    "fastapi", "uvicorn", "celery", "redis", "pydantic", "pydantic-settings",
    "httpx", "numpy", "opencv-python-headless", "pypdfium2", "pypdf", "pillow",
    "onnxruntime", "faiss-cpu", "tokenizers", "pytest", "packaging", "rapidocr-onnxruntime",
    "paddleocr", "paddlepaddle",
]

MANUAL = [
    ("Spring Boot", "3.2.5", "Apache-2.0", "https://github.com/spring-projects/spring-boot"),
    ("MyBatis-Plus", "3.5.7", "Apache-2.0", "https://github.com/baomidou/mybatis-plus"),
    ("JJWT", "0.12.6", "Apache-2.0", "https://github.com/jwtk/jjwt"),
    ("PDFBox", "3.0.2", "Apache-2.0", "https://github.com/apache/pdfbox"),
    ("sqlite-jdbc", "3.46.0.0", "Apache-2.0", "https://github.com/xerial/sqlite-jdbc"),
    ("ZXing Core", "3.5.3", "Apache-2.0", "https://github.com/zxing/zxing"),
    ("metadata-extractor", "2.19.0", "Apache-2.0", "https://github.com/drewnoakes/metadata-extractor"),
    ("H2 Database", "2.x", "MPL-2.0 / EPL-1.0", "https://github.com/h2database/h2database"),
    ("Vue", "3.4.x", "MIT", "https://github.com/vuejs/core"),
    ("Element Plus", "2.8.x", "MIT", "https://github.com/element-plus/element-plus"),
    ("ECharts", "5.5.x", "Apache-2.0", "https://github.com/apache/echarts"),
    ("KaTeX", "0.16.x", "MIT", "https://github.com/KaTeX/KaTeX"),
    ("Pinia", "2.2.x", "MIT", "https://github.com/vuejs/pinia"),
    ("Vue Router", "4.4.x", "MIT", "https://github.com/vuejs/router"),
    ("Vite", "5.4.x", "MIT", "https://github.com/vitejs/vite"),
    ("cn-math-taxonomy", "v2026.11.27", "CC BY-NC 4.0", "https://github.com/xiaoyang111222/cn-math-taxonomy"),
    ("bge-small-zh-v1.5 (ONNX)", "v1.5", "MIT", "https://www.modelscope.cn/models/BAAI/bge-small-zh-v1.5"),
    ("PaddleOCR（可选 OCR）", "3.x", "Apache-2.0", "https://github.com/PaddlePaddle/PaddleOCR"),
    ("PaddlePaddle（可选 OCR 推理）", "3.x", "Apache-2.0", "https://github.com/PaddlePaddle/Paddle"),
]


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rows = []
    for name in PACKAGES:
        try:
            dist = meta.distribution(name)
            version = dist.version
            license_text = dist.metadata.get("License") or ""
            copied = None
            for file in dist.files or []:
                file_name = str(file)
                if "LICENSE" in file_name.upper() or "COPYING" in file_name.upper():
                    source = dist.locate_file(file)
                    if source.is_file():
                        target = OUT_DIR / f"pypi_{name.replace('-', '_')}.txt"
                        shutil.copyfile(source, target)
                        copied = target.name
                        break
            rows.append((name, version, license_text.splitlines()[0] if license_text else "见归档文本", copied or "未随包提供"))
        except Exception:
            rows.append((name, "-", "未安装", "未归档"))

    lines = ["# 第三方许可证归档", "",
             "本目录归档运行时依赖的许可证文本。Python 依赖从已安装包中提取，",
             "Java 与前端依赖以官方仓库许可证为准，构建时未修改其许可证声明。", "",
             "| 组件 | 版本 | 许可证 | 归档文件 |", "|---|---|---|---|"]
    for item in rows:
        lines.append(f"| {item[0]} | {item[1]} | {item[2]} | {item[3]} |")
    lines.extend(["", "## 手工登记（Java / 前端 / 数据集）", "",
                  "| 组件 | 版本 | 许可证 | 官方地址 |", "|---|---|---|---|"])
    for item in MANUAL:
        lines.append(f"| {item[0]} | {item[1]} | {item[2]} | {item[3]} |")
    lines.extend([
        "",
        "## 合规说明",
        "",
        "- 内置向量模型 `ai-service/models/bge-small-zh-v1.5/model.onnx` 来自 BAAI，MIT 许可，允许随项目分发与商用。",
        "- 运行时 Python / Java 依赖均为 MIT、Apache-2.0、BSD 或 MPL 等商业友好协议。",
        "- `cn-math-taxonomy` 为 CC BY-NC 4.0：比赛阶段署名使用，商业交付前须替换自建语料或取得授权。",
        "- 项目未引入 GPL-3.0（MaxKB）与 AGPL-3.0（PyMuPDF）组件。",
    ])
    (OUT_DIR / "INDEX.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"LICENSES_ARCHIVED packages={len(rows)} dir={OUT_DIR}")


if __name__ == "__main__":
    main()
