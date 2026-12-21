# 知阅启思提交材料入口

更新日期：2026-12-22。正式参赛正文以本目录下 `submission/` 的六份材料为准；`plan/` 与 `planning/` 中注明历史的方案不作为本次提交正文。`planning/知阅启思-项目制作计划书` 是正式计划书的便捷副本；`planning/知阅启思-答辩PPT大纲与逐页演练稿` 及既有PPT均为历史演示参考，不属于本轮文档交付，不声称与新正文同步。

| 顺序 | 材料 | PDF | Word | 源文件 |
|---|---|---|---|---|
| 1 | 项目计划书 | [01-project-plan.pdf](submission/01-project-plan.pdf) | [Word](submission/01-project-plan.docx) | [LaTeX](submission/01-project-plan.tex) |
| 2 | 设计及创新性分析报告 | [02-design-innovation.pdf](submission/02-design-innovation.pdf) | [Word](submission/02-design-innovation.docx) | [LaTeX](submission/02-design-innovation.tex) |
| 3 | 技术研究报告 | [03-technical-research.pdf](submission/03-technical-research.pdf) | [Word](submission/03-technical-research.docx) | [LaTeX](submission/03-technical-research.tex) |
| 4 | 项目开发文档 | [04-development-doc.pdf](submission/04-development-doc.pdf) | [Word](submission/04-development-doc.docx) | [LaTeX](submission/04-development-doc.tex) |
| 5 | 项目测试文档 | [05-test-doc.pdf](submission/05-test-doc.pdf) | [Word](submission/05-test-doc.docx) | [LaTeX](submission/05-test-doc.tex) |
| 6 | AI辅助编程交互记录 | [06-ai-interaction-record.pdf](submission/06-ai-interaction-record.pdf) | [Word](submission/06-ai-interaction-record.docx) | [LaTeX](submission/06-ai-interaction-record.tex) |

两份支撑报告为 [技术架构与验证边界](TECHNICAL_OVERVIEW_20261221.pdf) 和 [功能核验事实底稿](FUNCTION_VERIFICATION_20261221.pdf)。修复前发现见 [12/21审计记录](PROJECT_AUDIT_20261221.md)；本轮修复、最新自动化结果、浏览器验证及部署状态统一见 [12/22修复验收记录](PROJECT_FIX_VERIFICATION_20261222.md)。正式PDF的最新回归摘要统一维护在 [verification-data.tex](submission/verification-data.tex)，避免多处手工填数。

知识包按 `data/knowledge/subjects/registry.json` 的30个学科分片相加：4,556知识点、40,448卡片、6,531先修边。运行库中的演示及迁移补充记录另计。历史文档内的6,462边和旧测试数字只代表当时记录。

AI过程证据见 [本会话摘录与工程日志索引](submission/evidence/current-session-excerpts.md)。已有记录不能还原未取得的历史提示词、精确模型ID和聊天截图；本次补入可核对的真实摘录，不伪造历史轨迹。官方模板允许将原始会话导出作为补充材料，并未把某一种JSONL格式规定为唯一提交形式。

提交前需继续确认的事实：真实手机号收码、手机真机采集、多字迹复杂卷、30学科线上模型效果、Anki客户端导入、独立用户试用与学习收益。通知式复习提醒仍为规划；导出Anki新卡不迁移本站FSRS学习状态。当前修复版上线状态见本轮复查记录；历史公网成功不能替代本轮上线验收。

当前修复版验证与上线状态：前端60项与生产构建通过；后端162项中161通过、1项短信探针跳过，0失败，覆盖率门禁通过，package 在干净 worktree 构建成功；AI全量259项通过、覆盖率86.88%；线上9类页面与任务1030真实上传解析实测通过，新版已部署公网（备份路径见复查记录）。真实手机收码、多字迹/多设备、Anki客户端导入与独立用户试用仍待项目方补充。不得把自动化与单份样卷结果扩大为全部真实输入或全部设备的验收。

PDF构建：进入 `docs/submission` 运行 `build.bat` 或 `bash build.sh`，需要XeLaTeX。六份正式材料各自的同名Word与PDF同正文同步。`planning/知阅启思-项目制作计划书.md/.docx` 由正式第1份计划书生成，作为便捷副本；逐页演练稿和既有PPT均保留为历史参考；本轮按用户要求不制作或更新PPT，也不将旧演练稿算作新文档。工作区外层同名文件是便捷副本，以本指南列出的仓库内正文为源。使用前核对内容及数据，不以文件时间判断已同步。
