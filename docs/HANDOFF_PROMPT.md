# 知阅启思 · 交接提示词（给下一位开发者/AI）

> 更新日期：2026-12-27。先读本文件，再读 [DELIVERY_HANDOFF.md](DELIVERY_HANDOFF.md) 与 [README.md](../README.md)。

## 1. 项目一句话

知阅启思是面向大学生的纸质试卷与手写笔记 AI 研学平台：拍照/PDF 上传 → 脱敏与双档识别 → 结构化切题 → 34 学科知识归因（三层防幻觉引用校验）→ 学情看板与先修根因 → FSRS 复习与变式批改 → PDF/Obsidian/Anki 导出。

## 2. 比赛与当前阶段

- 赛事：第二十届全国大学生软件创新大赛，赛题一「AI 赋能学习生产力——面向移动终端的场景创新」。
- 区域赛初赛截止：2027-01-15 18:00；初赛必交项目计划书，展示视频可选；复赛/决赛必须交展示视频。
- 当前主稿：`docs/preliminary/知阅启思-初赛项目计划书.pdf`（22 页，XeLaTeX 流程生成）。
- 配套六份材料：`docs/submission/01`–`06`，按官方附件 7 模板组织，含文档修订历史；提交入口见 [SUBMISSION_GUIDE.md](SUBMISSION_GUIDE.md)。
- 匿名评审：提交材料不得出现学校、姓名、指导教师、个人域名或本地用户路径。

## 3. 当前事实口径（2026-12-27）

- 知识库：34 学科（11 门大学核心课 + 23 门 K-12 扩展）、4,649 知识点、41,048 张知识卡片、6,634 条先修边。
- 测试：前端 18 文件 71 项通过；后端 173 项中 172 通过、1 项外部短信探针跳过、0 失败；AI 281 项通过、覆盖率 86.15%。
- 公网：<https://zhiyue.dreamlast.cn>（HTTPS）；单台 2 核 4 GB 云服务器，systemd + Nginx。
- 演示：根目录 `知阅启思-演示视频口播稿-5分钟.md/.docx`，流程见 [DEMO_SCRIPT.md](DEMO_SCRIPT.md)。
- 关键实测：快档 10 页 44 题 F1 1.000、单页视觉 P50 3.81 s / P95 6.13 s；44 条可控输出引用违规率 0.00%、拒答率 9.09%。

## 4. 代码与运行

- 后端：`backend/`（Spring Boot 3.2.5，Java 17，MyBatis-Plus）；demo 模式 `mvn -q spring-boot:run "-Dspring-boot.run.profiles=demo"`。
- AI：`ai-service/`（FastAPI + Celery + OpenCV + FAISS + ONNX）；`.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000`。
- 前端：`frontend/`（Vue 3 + TypeScript + Vite 5 + PWA）；`npm run dev -- --port 5173`。
- 一键脚本：`.\start_demo.ps1`（H2 演示）、`.\start_prod.ps1`（MySQL + Redis + Celery + 前端构建）。
- 数据：`data/knowledge/subjects/registry.json`；索引文件不入库，部署时需上传。
- 密钥：只放 `.env` / `ai-service/.env`，不写进代码与提交材料。

## 5. 不可破坏的约束

1. 统一响应 `{"code":0,"message":"ok","data":...,"traceId":"..."}`。
2. 16 张用户业务表必须保留 `user_id` 租户隔离；跨用户返回 404。
3. Java ↔ Python 内部接口必须校验 `X-Timestamp`、`X-Trace-Id`、`X-Sign`。
4. 前端改动后必须跑 `npm run test` 与 `npm run build`；保留现有视觉风格与动效。
5. 提交材料修改后必须重建 PDF/Word、检查匿名与数字一致性。
6. 公网部署不得影响服务器上其他项目（80 端口项目不动）。

## 6. 已知缺口（不要写成已完成）

- 真实同学访谈、问卷与长期试用反馈。
- 真实手机短信收码全链路。
- Android APK 打包与真机验收（仓库有 Capacitor 壳，但无 APK）。
- 多字迹/斜拍/长解答样本；Anki 客户端实际导入；写队列并发压测。

## 7. 文档地图

- [README.md](../README.md)：项目总览、启动、测试。
- [DELIVERY_HANDOFF.md](DELIVERY_HANDOFF.md)：当前交付状态与部署。
- [SUBMISSION_GUIDE.md](SUBMISSION_GUIDE.md) / [SUBMISSION_REVIEW_20261227.md](SUBMISSION_REVIEW_20261227.md)：提交材料入口与逐份复查。
- [DEMO_SCRIPT.md](DEMO_SCRIPT.md) / 根目录 5 分钟口播稿：演示与录屏。
- [TECHNICAL_DEFENSE_QA.md](TECHNICAL_DEFENSE_QA.md)：答辩问答。
- [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md)：发布检查。
- [ONE_CLICK_DEMO_GUIDE.md](ONE_CLICK_DEMO_GUIDE.md)：本地一键演示。
- [DOC_INDEX.md](DOC_INDEX.md)：全部文档状态索引。
