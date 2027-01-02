# 知阅启思 · 文档总索引

> 更新日期：2027-01-02。文档分三类：**当前有效**（随版本维护）、**证据/专项**（固定样本与报告）、**历史记录**（保留当时口径，不作为当前结论）。

## 一、当前有效文档

| 文档 | 用途 |
|---|---|
| [README.md](../README.md) | 项目总览、架构、启动、测试与文档入口 |
| [DELIVERY_HANDOFF.md](DELIVERY_HANDOFF.md) | 当前交付状态、部署、复测结果、边界与后续事项 |
| [SUBMISSION_GUIDE.md](SUBMISSION_GUIDE.md) | 初赛主稿与六份提交材料入口、构建命令、统计口径 |
| [SUBMISSION_REVIEW_20261227.md](SUBMISSION_REVIEW_20261227.md) | 按官方模板逐份复查结果与修订记录 |
| [DEMO_SCRIPT.md](DEMO_SCRIPT.md) | 5 分钟演示流程与录屏指南 |
| [知阅启思-演示视频口播稿-5分钟.md](知阅启思-演示视频口播稿-5分钟.md) / [.docx](知阅启思-演示视频口播稿-5分钟.docx) | 5 分钟演示视频逐段画面操作与旁白 |
| [TECHNICAL_DEFENSE_QA.md](TECHNICAL_DEFENSE_QA.md) | 技术答辩问答 |
| [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md) | 发布与提交前检查清单 |
| [HANDOFF_PROMPT.md](HANDOFF_PROMPT.md) | 给下一位开发者/AI 的交接提示词 |
| [ONE_CLICK_DEMO_GUIDE.md](ONE_CLICK_DEMO_GUIDE.md) | 本地 H2 一键演示指南 |
| [SMS_SETUP.md](SMS_SETUP.md) | 短信/邮箱验证码环境变量配置说明 |
| [PRECISE_PARSE_MINERU.md](PRECISE_PARSE_MINERU.md) | 精档解析与 MinerU 可选增强说明 |
| [PROFILE_METHODOLOGY.md](PROFILE_METHODOLOGY.md) | 认知画像与预测方法说明 |

## 二、证据与专项报告（固定样本，口径以文中日期为准）

| 文档 | 说明 |
|---|---|
| [EVAL_REPORT.md](EVAL_REPORT.md) | 检索、视觉、多学科分片评测报告（含 24/30 包历史口径说明） |
| [SEMANTIC_EVAL_REPORT.md](SEMANTIC_EVAL_REPORT.md) | 同义改写语义检索评测 |
| [REAL_PAPER_EVAL.md](REAL_PAPER_EVAL.md) | 真实试卷样本评测记录 |
| [BENCHMARK_BASELINE.md](BENCHMARK_BASELINE.md) / [BENCHMARK_CAPTURE.md](BENCHMARK_CAPTURE.md) / [BENCHMARK_COLLECTION_GUIDE.md](BENCHMARK_COLLECTION_GUIDE.md) | 视觉基准与采集说明 |
| [E2E_CROSS_SERVICE_REPORT.md](E2E_CROSS_SERVICE_REPORT.md) / [E2E_CELERY_MODE_REPORT.md](E2E_CELERY_MODE_REPORT.md) | 跨服务与队列闭环报告 |
| [FINAL_ACCEPTANCE_REPORT.md](FINAL_ACCEPTANCE_REPORT.md) | 历史最终验收报告 |
| [FUNCTION_VERIFICATION_20261221.pdf](FUNCTION_VERIFICATION_20261221.pdf) / [TECHNICAL_OVERVIEW_20261221.pdf](TECHNICAL_OVERVIEW_20261221.pdf) | 功能验证与技术概览（2026-12-21） |
| [CODE_HYGIENE.md](CODE_HYGIENE.md) | 代码卫生扫描记录 |

## 三、历史记录（保留过程，不作为当前结论）

| 文档 | 说明 |
|---|---|
| [PROJECT_FIX_VERIFICATION_20261222.md](PROJECT_FIX_VERIFICATION_20261222.md) | 2026-12-22 修复与公网验证记录 |
| [PROJECT_AUDIT_20261221.md](PROJECT_AUDIT_20261221.md) | 2026-12-21 全栈审计记录 |
| [QA_THREE_ROUNDS_20261221.md](QA_THREE_ROUNDS_20261221.md) | 2026-12-21 三轮 QA 记录 |
| [HANDOFF_AI_WORKLOG.md](HANDOFF_AI_WORKLOG.md) | 开发过程工作记录 |
| `docs/planning/`、`docs/plan/` | 早期规划稿与旧版 LaTeX（含 30 学科旧口径） |
| `docs/submission/evidence/current-session-excerpts.md` | 协作阶段摘录（历史口径，已注明最新数据位置） |

## 四、提交材料

- 初赛主稿：[preliminary/知阅启思-初赛项目计划书.pdf](preliminary/知阅启思-初赛项目计划书.pdf)（22 页，9 图 11 表，三级可点击目录）
- 六份材料：[submission/01-project-plan.pdf](submission/01-project-plan.pdf) 至 [06-ai-interaction-record.pdf](submission/06-ai-interaction-record.pdf)
- 共享回归数据：[submission/verification-data.tex](submission/verification-data.tex)
- 官方模板与附件：`docs/planning/swcontest20/`

## 五、维护规则

1. 当前数据只改「当前有效文档」与 `verification-data.tex`，历史记录不再回写新数字。
2. 修改六份 `.tex` 后：`docs/submission/build.bat`（或逐份 `xelatex` 两次）→ `python tools/sync_office.py --words`。
3. 修改初赛计划书 `.md` 后：`python tools/build_preliminary_tex.py` → `python tools/build_preliminary_docx.py` → `python tools/audit_preliminary_plan.py`。
4. 提交材料不得出现学校、姓名、指导教师、个人域名、本地用户路径；Word 图片描述属性也需检查。
