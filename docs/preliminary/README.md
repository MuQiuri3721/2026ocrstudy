# 初赛项目计划书（V2.0）

当前区域赛初赛主稿：`知阅启思-初赛项目计划书.pdf`（XeLaTeX 学术黑白印刷排版，共 21 页：无页码封面 + 罗马页码 `I` 目录 + 正文 1–19 页）及同源 Word 伴生稿 `知阅启思-初赛项目计划书.docx`。两者共享唯一 Markdown 事实源 `知阅启思-初赛项目计划书.md` 与 5 张 300 DPI 高清插图（`figures/fig1_arch.png` 至 `fig5_roadmap.png`），根目录外层同步保留同名便捷副本且 SHA-256 哈希一致。

## 构建与五道闸复查流水线

在仓库根目录 `zhiyue-qisi/` 下按序执行：

1. 生成 5 张 300 DPI 插图：`python tools/draw_preliminary_figures.py`
2. 生成 XeLaTeX 排版 PDF（双编译自动目录 + PyMuPDF 清洗元数据）并同步外层副本：`python tools/build_preliminary_tex.py`
3. 生成同源 Word 伴生稿（经 Word COM 刷新目录）并同步外层副本：`python tools/build_preliminary_docx.py`
4. 运行五道闸自动审计（事实数字/图表顺序/哈希同步、去 AI 味、PyMuPDF 排版与表列碰撞断言、21 页渲染供 Visual Judge 盲评、100 分评分标准与匿名合规）：`python tools/audit_preliminary_plan.py`

> 说明：早期 V1.0 的 `tools/build_preliminary_plan.py` 与 `tools/render_preliminary_plan.py` 保留作历史参考，不再作为当前主稿生成入口。

## 官方依据与合规口径

- 依据《第二十届全国大学生软件创新大赛参赛通知》及 `docs/planning/swcontest20/` 全部官方附件（附件 1 赛题详情、附件 2 可支持能力清单、附件 6 流程安排、附件 7 项目计划书模板、附件 8 区域初赛 100 分评分标准）。
- 全篇与嵌入截图均通过严格匿名评审审查，不含学校名称、团队成员姓名、指导教师姓名、个人账号、个人域名或未脱敏敏感信息。
- 所有性能、测试与知识库统计均来自实测代码与仓库记录，明确标注硬件配置、样本口径与当前尚未开展的外部验证边界，不夸大、不编造。
- 本轮未修改任何 PPT，未执行自动提交或远程推送。
