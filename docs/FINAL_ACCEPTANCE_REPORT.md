# 知阅启思 · 最终全链路验收报告

- 执行时间：2026-12-10T21:14:00
- 结论：PASS
- 环境：SpringBoot `demo`（H2）+ FastAPI `INLINE_EXEC_MODE`
- 复现命令：`python ai-service/scripts/final_acceptance.py`

| 验收项 | 结果 | 说明 |
|---|---|---|
| SpringBoot demo + FastAPI inline 启动 | PASS | java=18080 ai=18000 |
| demo 登录 | PASS | username=demo |
| 7 学科配置公开可用 | PASS | codes=['math_high', 'math_junior', 'physics_high', 'chemistry_high', 'english_high', 'chinese_high', 'cs_408'] |
| 五维画像 + 7 日计划 + 打点容器 | PASS | archetype=concept_refiner |
| AI/本地画像导师评语 3 条 | PASS | model=deterministic_rule |
| 跨学科能力矩阵 | PASS | rows=3 |
| 7 日计划打卡 upsert | PASS | completedDays=1 |
| Obsidian 双链星图节点与边 | PASS | nodes=10 edges=28 |
| 星图同时包含 Wikilink 与先修边 | PASS | relations=['prerequisite', 'wikilink'] |
| Vault 五类目录与 Wikilink | PASS | files=10 links=27 |
| Obsidian 批注反向导入与查询 | PASS | noteKeys=['02-错题原子卡/T-DEMO-004-Q1-虚拟内存.md'] |
| 重新导出自动回填用户批注 | PASS | path=02-错题原子卡/T-DEMO-004-Q1-虚拟内存.md |
| 本地增量同步首次落盘 | PASS | vault=E:\kaifa\软件创新大赛\zhiyue-qisi\backend\data\demo\obsidian-vaults\user-1\final-211423 created=10 |
| 二次同步保留用户批注 | PASS | preserved=7 |
| 非法 vaultDirName 被拒绝 | PASS | http=400 |
| 多轮苏格拉底持久化与轮次感知 | PASS | round=2 messages=4 |
| 苏格拉底历史可重置 | PASS | deleted=4 |
| AI/本地变式真批改 | PASS | score=0 verdict=wrong |
| 自适应薄弱攻坚组卷 | PASS | quizId=QUIZ-C8E29615 count=3 |
| 完整试卷流水线终态落库 | PASS | taskNo=T20261210211425853 status=SUCCEEDED questions=3 cited=3 |
| Markdown 研学报告导出 | PASS | bytes=3443 |
| Anki .apkg ZIP + 真实 SQLite collection.anki2 | PASS | bytes=7371 notes=38 cards=38 |
| 错题 PDF 复习卷可下载 | PASS | bytes=47426 |
| 多卷成长对比 + AI 考前冲刺教练 | PASS | exams=5 coachModel=deterministic_rule |
| 90 天学习活跃度热力图 | PASS | cells=90 events=23 active=3 |

## 结论

- Wave 7 Anki 真实 SQLite 记忆卡包、A4 错题 PDF 复习卷、多卷成长对比、90 天热力图与 AI 考前冲刺教练均通过真实跨进程验收。
- Wave 6 个人画像、Obsidian 双向同步、多轮苏格拉底、AI 变式真批改与自适应组卷均通过真实跨进程验收。
- 多学科配置、五维画像、打卡、星图、Vault 导出、批注回流、自适应组卷与完整试卷流水线全部 PASS。
