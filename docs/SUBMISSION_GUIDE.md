# 知阅启思提交材料入口

## 当前区域初赛主稿（V2.0）

初赛必交材料为《项目计划书》；后续阶段所需的技术、开发、测试等五份报告保留在 `submission/` 目录供复赛/决赛储备。当前初赛主稿已按《附件 1 赛题详情》《附件 6 流程安排》《附件 7 项目计划书模板》及《附件 8 区域初赛 100 分评分标准》深度重写，并采用“单一 Markdown 事实源 → 5 张 300 DPI 高清插图 → XeLaTeX 正式 PDF 主稿 + 同源 Word 伴生稿 → 五道闸自动审计 + 独立全页视觉盲评”的工程化流水线产出。

- [初赛项目计划书 PDF（正式提交主稿）](preliminary/知阅启思-初赛项目计划书.pdf)
- [初赛项目计划书 Word（同源可编辑伴生稿）](preliminary/知阅启思-初赛项目计划书.docx)
- [正文唯一事实源 Markdown](preliminary/知阅启思-初赛项目计划书.md)
- [构建与五道闸说明](preliminary/README.md)

此版本包含无页码匿名封面、罗马页码 `I` 自动目录、1–19 页正文（11 张学术三线表、5 张 300 DPI 架构/状态机/基准/实景/路线图、3 组核心数学公式、7 条实证参考文献与 100 分评分标准逐项对应附录），并通过匿名合规审查与五道闸验收。下表中的 `submission/01-project-plan` 保留为早期整套六件套的旧版计划书参考；其余五份材料供后续复赛阶段使用。本轮未修改 PPT。

官方依据：[参赛通知第6—7页](https://staticfile.eduplus.net/athena/richText/9ed9abcb41cc4cbda5351373a43fa9d1.pdf)。参考版式PDF属于其他赛事，未沿用其赛事名称、标识、参赛编号或项目内容。

## 原整套材料与后续阶段储备

更新日期：2026-12-22。正式参赛正文以本目录下 `submission/` 的六份材料为准；`plan/` 与 `planning/` 中注明历史的方案不作为本次提交正文。`planning/知阅启思-项目制作计划书` 是正式第 1 份计划书的便捷副本；既有 PPT 及逐页演练稿保留为历史演示参考，不作为本轮新交付文档。

| 顺序 | 材料 | PDF | Word | 源文件 |
|---|---|---|---|---|
| 1 | 项目计划书 | [01-project-plan.pdf](submission/01-project-plan.pdf) | [Word](submission/01-project-plan.docx) | [LaTeX](submission/01-project-plan.tex) |
| 2 | 设计及创新性分析报告 | [02-design-innovation.pdf](submission/02-design-innovation.pdf) | [Word](submission/02-design-innovation.docx) | [LaTeX](submission/02-design-innovation.tex) |
| 3 | 技术研究报告 | [03-technical-research.pdf](submission/03-technical-research.pdf) | [Word](submission/03-technical-research.docx) | [LaTeX](submission/03-technical-research.tex) |
| 4 | 项目开发文档 | [04-development-doc.pdf](submission/04-development-doc.pdf) | [Word](submission/04-development-doc.docx) | [LaTeX](submission/04-development-doc.tex) |
| 5 | 项目测试文档 | [05-test-doc.pdf](submission/05-test-doc.pdf) | [Word](submission/05-test-doc.docx) | [LaTeX](submission/05-test-doc.tex) |
| 6 | AI 辅助编程交互记录 | [06-ai-interaction-record.pdf](submission/06-ai-interaction-record.pdf) | [Word](submission/06-ai-interaction-record.docx) | [LaTeX](submission/06-ai-interaction-record.tex) |

- **知识包统计口径**：按 `data/knowledge/subjects/registry.json` 的 34 个学科分片（含 11 门大学理工/计算机原创核心课 + 23 门 K-12 扩展分片）相加，合计 **4,649 知识点、41,048 张卡片、6,634 条先修依赖边**。
- **共享回归数据**：六份材料的基线测试与线上验证数据维护在 [verification-data.tex](submission/verification-data.tex)；本轮新增 4 门大学核心专业课（概率论与数理统计、离散数学、数据库系统原理、软件工程）、产品首页与第二轮线上验收缺陷修复后，前端最新回归为 **15 文件 61/61 通过**、Playwright 双端 0 报错/0 溢出，后端 161 通过 / 1 跳过 / 0 失败，AI 259 通过 / 86.97% 覆盖率，公网 34 学科接口及 4 门新增大学课程自动路由检索全链路通过。
- **过程证据索引**：[current-session-excerpts.md](submission/evidence/current-session-excerpts.md)（已匿名脱敏，不含账号、密钥及内部备份路径）。
- **PDF 与 Word 构建**：进入 `docs/submission` 运行 `build.bat`（或 `bash build.sh`）编译全部 6 份 PDF（需 `xelatex`）；在仓库根目录运行 `tools/sync_office.py --words` 同步生成同名 `.docx` 及便捷副本。
- **提交前提示**：六份正式提交材料已完成匿名审查（无学校、姓名、指导教师、个人账号及预算信息）。后续可按需补充真实手机号短信收码、多机型真机采集、Anki 客户端导入及独立用户长期试用记录。
