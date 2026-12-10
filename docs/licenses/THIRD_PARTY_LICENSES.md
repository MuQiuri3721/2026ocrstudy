# 第三方依赖许可证清单

> 版本：v0.1.0　整理时间：2026-12-10
> 结论：三端运行时依赖均为 MIT / Apache-2.0 / BSD / LGPL / MPL 等商业友好协议，
> **未引入 GPL-3.0、AGPL-3.0，未包含 PyMuPDF 与 PyTorch**。

## 一、后端（Java）

| 组件 | 版本 | 许可证 |
|---|---|---|
| Spring Boot / Spring Security / Spring Data Redis / Spring Mail | 3.2.5 | Apache-2.0 |
| MyBatis-Plus | 3.5.7 | Apache-2.0 |
| JJWT（jjwt-api / impl / jackson） | 0.12.6 | Apache-2.0 |
| Apache PDFBox | 3.0.2 | Apache-2.0 |
| sqlite-jdbc（Anki collection.anki2） | 3.46.0.0 | Apache-2.0 |
| ZXing Core（二维码回链） | 3.5.3 | Apache-2.0 |
| metadata-extractor | 2.19.0 | Apache-2.0 |
| MariaDB Connector/J | 3.4.1 | LGPL-2.1 |
| H2 Database（仅 demo/test） | 2.x | MPL-2.0 / EPL-1.0 |
| Lombok（编译期） | 1.18.x | MIT |
| Jackson | 2.15.x | Apache-2.0 |
| SLF4J / Logback | 2.x / 1.4.x | MIT / EPL-1.0 |

> 说明：数据库驱动选择 MariaDB Connector/J 而非 MySQL Connector/J，规避 GPLv2 在闭源商业交付中的授权不确定性。

## 二、AI 服务（Python）

| 组件 | 版本 | 许可证 |
|---|---|---|
| FastAPI | 0.115.6 | MIT |
| Uvicorn | 0.34.0 | BSD-3-Clause |
| Celery / Kombu | 5.3.6 / 5.4.0 | BSD-3-Clause |
| redis-py | 5.2.1 | MIT |
| Pydantic / pydantic-settings | 2.10.4 / 2.7.0 | MIT |
| HTTPX | 0.28.1 | BSD-3-Clause |
| NumPy | 1.26.4 | BSD-3-Clause |
| OpenCV（headless） | 4.10.0.84 | Apache-2.0 |
| pypdfium2 | 4.30.0 | Apache-2.0 / BSD-3-Clause |
| pypdf | 5.1.0 | BSD-3-Clause |
| Pillow | 10.4.0 | HPND |
| ONNX Runtime | 1.20.1 | MIT |
| FAISS（faiss-cpu） | 1.9.0 | MIT |
| Tokenizers | 0.20.3 | Apache-2.0 |
| pytest（开发期） | 8.3.4 | MIT |

## 三、前端（Vue）

| 组件 | 版本 | 许可证 |
|---|---|---|
| Vue | 3.4.x | MIT |
| Vue Router | 4.4.x | MIT |
| Pinia | 2.2.x | MIT |
| Element Plus | 2.8.x | MIT |
| ECharts | 5.5.x | Apache-2.0 |
| KaTeX | 0.16.x | MIT |
| Axios | 1.7.x | MIT |
| Vite | 5.4.x | MIT |
| TypeScript | 5.5.x | Apache-2.0 |

## 四、数据与素材

| 资源 | 版本 | 许可证 | 使用边界 |
|---|---|---|---|
| cn-math-taxonomy | v2026.11.27 | CC BY-NC 4.0 | 比赛阶段署名使用；商业交付前替换自建语料或取得授权 |
| 高中数学课程标准 | 公开文件 | 政府公开文件 | 仅作知识点对齐依据 |

## 五、明确排除的组件

| 组件 | 许可证 | 排除原因 |
|---|---|---|
| PyMuPDF (fitz) | AGPL-3.0 | 网络服务强传染，商业交付风险 |
| MaxKB | GPL-3.0 | 传染性许可 |
| PyTorch / PaddlePaddle / MinerU / YOLO | BSD/Apache 混合 | 镜像 5–10 GB，与 8 GB 单机交付目标冲突 |

## 六、归档位置

- 许可证文本：`docs/licenses/pypi_*.txt`
- 汇总索引：`docs/licenses/INDEX.md`
- 本清单：`docs/licenses/THIRD_PARTY_LICENSES.md`
