# 知阅启思提交材料入口

更新日期：2026-12-22。正式参赛正文以本目录下 `submission/` 的六份材料为准；`plan/` 与 `planning/` 中注明历史的方案不作为本次提交正文。`planning/知阅启思-项目制作计划书` 是正式第 1 份计划书的便捷副本；既有 PPT 及逐页演练稿保留为历史演示参考，不作为本轮新交付文档。

| 顺序 | 材料 | PDF | Word | 源文件 |
|---|---|---|---|---|
| 1 | 项目计划书 | [01-project-plan.pdf](submission/01-project-plan.pdf) | [Word](submission/01-project-plan.docx) | [LaTeX](submission/01-project-plan.tex) |
| 2 | 设计及创新性分析报告 | [02-design-innovation.pdf](submission/02-design-innovation.pdf) | [Word](submission/02-design-innovation.docx) | [LaTeX](submission/02-design-innovation.tex) |
| 3 | 技术研究报告 | [03-technical-research.pdf](submission/03-technical-research.pdf) | [Word](submission/03-technical-research.docx) | [LaTeX](submission/03-technical-research.tex) |
| 4 | 项目开发文档 | [04-development-doc.pdf](submission/04-development-doc.pdf) | [Word](submission/04-development-doc.docx) | [LaTeX](submission/04-development-doc.tex) |
| 5 | 项目测试文档 | [05-test-doc.pdf](submission/05-test-doc.pdf) | [Word](submission/05-test-doc.docx) | [LaTeX](submission/05-test-doc.tex) |
| 6 | AI 辅助编程交互记录 | [06-ai-interaction-record.pdf](submission/06-ai-interaction-record.pdf) | [Word](submission/06-ai-interaction-record.docx) | [LaTeX](submission/06-ai-interaction-record.tex) |

- **知识包统计口径**：按 `data/knowledge/subjects/registry.json` 的 30 个学科分片相加，合计 **4,556 知识点、40,448 张卡片、6,531 条先修依赖边**。
- **共享回归数据**：六份材料的最新测试与线上验证数据统一维护在 [verification-data.tex](submission/verification-data.tex)（前端 60/60、后端 161 通过 / 1 跳过 / 0 失败、AI 259 通过 / 86.88% 覆盖率、公网 9 类页面及真实手写样卷异步队列全链路通过）。
- **过程证据索引**：[current-session-excerpts.md](submission/evidence/current-session-excerpts.md)（已匿名脱敏，不含账号、密钥及内部备份路径）。
- **PDF 与 Word 构建**：进入 `docs/submission` 运行 `build.bat`（或 `bash build.sh`）编译全部 6 份 PDF（需 `xelatex`）；在仓库根目录运行 `tools/sync_office.py --words` 同步生成同名 `.docx` 及便捷副本。
- **提交前提示**：六份正式提交材料已完成匿名审查（无学校、姓名、指导教师、个人账号及预算信息）。后续可按需补充真实手机号短信收码、多机型真机采集、Anki 客户端导入及独立用户长期试用记录。
