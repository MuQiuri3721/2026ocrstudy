> 文档状态（2026-12-27）：本文为历史或专项证据记录，文中测试计数与知识包口径为当时结果；当前有效结论见 [DELIVERY_HANDOFF.md](DELIVERY_HANDOFF.md) 与 [SUBMISSION_REVIEW_20261227.md](SUBMISSION_REVIEW_20261227.md)。

# 真实公开试卷批次评测

- 执行时间：2026-12-11T10:07:09
- 服务地址：`http://127.0.0.1:18089`（Docker 全栈，MySQL + Redis + Celery + RapidOCR + qwen-plus）
- 样本来源：`data/samples/real/`，公开高考数学真题 PDF（CC BY 4.0，见同目录 `ATTRIBUTION.md`）
- 结论：PASS

| 试卷 | 页数 | 状态 | 题数 | 带引用归因 | 耗时(s) |
|---|---|---|---|---|---|
| 2024-北京卷-数学.pdf | 2 | SUCCEEDED | 2 | 2 | 45.6 |
| 2024-新高考1卷-数学.pdf | 2 | SUCCEEDED | 2 | 2 | 42.5 |
| 2025-全国1卷-数学.pdf | 2 | SUCCEEDED | 2 | 2 | 27.4 |

## 说明

- `PARTIAL` 表示部分断言被三层引用校验拒答，属于防幻觉预期行为；只要题目与引用归因落库即视为通过。
- 原卷为公开试题，不含学生个人信息；流水线仍执行页眉 PII 白幕脱敏。
- 复现：`python ai-service/scripts/eval_real_papers.py --base-url <地址>`。
