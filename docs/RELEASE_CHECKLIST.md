# 知阅启思 · 封版验证清单

> 历史证据声明（2026-12-21）：保留正文原执行日期、环境、样本与结果；本文不是当前版本的验收结论或提交主稿。当前材料见 [提交指南](SUBMISSION_GUIDE.md)，修复与最新回归见 [本轮复查记录](PROJECT_FIX_VERIFICATION_20261222.md)。


> 版本：v1.0.0　验证时间：2026-12-12
> 环境：Windows 10 / JDK 21（release 17）/ Maven 3.9.14 / Python 3.11.9 / Node 20
> 平台定位：全学段·多学科通用课程文档智能研学平台（内置小学 / 初中 / 高中 / 大学 30 个学科包，4,556 知识点）

## 一、自动化验证结果

| 项目 | 命令 | 实测结果 |
|---|---|---|
| 后端单元与集成测试 | `mvn -f zhiyue-qisi/backend/pom.xml test` | 148 项（1 跳过），Failures 0，Errors 0；JaCoCo LINE 83.01% / BRANCH 38.44%（门禁 80% / 28%）；BUILD SUCCESS（2026-12-17 复测） |
| AI 服务测试 | `cd ai-service; python -m pytest tests/ -q` | 230 passed；pytest-cov 总覆盖率 86.49%（门禁 85%） |
| 检索增强与属性测试 | `cd ai-service; python -m pytest -q` | 新增 ONNX 接线/维度守卫 5 项、BM25 混合检索 7 项、Hypothesis 属性测试 5 项，全部通过 |
| 前端单元测试与生产构建 | `npm test && npm run build`（`frontend/`） | Vitest 7 文件 32/32 passed；`vue-tsc --noEmit && vite build` 0 错误 |
| 30 学科包知识点 | `python scripts/import_taxonomy.py --all-k12` | 30 包合计 4,556 知识点（K-12 全 11 科 × 学段 + 大学 408 + 2026-12 新增模拟电子 / 数字电子 / 大学物理 / 程序设计 / 高等数学 / 线性代数） |
| 开源课程数据同步 | `python scripts/fetch_cn_taxonomy.py --ref main` | 拉取 topics/questions/课标 4 份 JSON（21.6MB）并写入 sha256 manifest，源目录不入库 |
| 知识卡片规模 | `python scripts/generate_cards.py --multi-subject` + `python scripts/enrich_knowledge_chunks.py` | 40,448 条卡片（2026-12-17 按 chunks.json 实测）：definition / criteria / method / pitfall / context 各 4,556（22,780）、example 13,014（真实题干+答案+解析）、curriculum 4,534（课标原文）、formula 120 |
| 全量知识入库 | `python scripts/export_knowledge_sql.py` | 4,556 知识点 / 6,462 先修边 / 40,448 卡片写入 SQL，Docker 01/02/03 与 H2 demo 自动加载 |
| 分片 FAISS 索引 | `python scripts/build_index.py --multi-subject` | 30 包全部 faiss=True（2026-12-17 复测，30/30 可加载），bge-small-zh-v1.5 ONNX 512 维，索引文件合计 79.00 MB（最大三片 19.63 MB） |
| 多学科召回延迟 | `python scripts/bench_faiss.py --multi-subject --report docs/EVAL_REPORT.md` | 每科 200 轮：FAISS P95 0.2053–1.4601 ms；混合检索 P95 11.57–18.70 ms（含在线编码），Recall@5 100%；LRU≤3 最坏常驻 19.63 MB |
| 多学科语义改写 | `python scripts/eval_semantic_paraphrase.py --per-subject 10` | 千问生成 90 条无原词改写提问，覆盖 9 学科：Recall@5 78.89%，稳态 P95 13.08 ms；报告 `docs/SEMANTIC_EVAL_REPORT.md` |
| 七类指标 | `python scripts/run_eval.py` | 切分 100%、红笔 100%、Top-3 97.73%、Top-5 97.73%、双校验违规率 0.00%、拒答率 9.09%、P95 29.163 ms（含 ONNX 编码） |
| 多形态试卷批量回归 | `python scripts/generate_sample_papers.py` + `run_vision_batch_eval.py` | 10 份/12 页，透视与光照稳定率 100%，页眉脱敏覆盖率 100%，单双栏 100%，红笔 100%，黑白降级 100%，单页 195.33 ms |
| 多页 PDF 回归 | `python scripts/eval_multipage_pdf.py` | 3 份/9 页，页数解析 100%，pageRange 6/6，切分与红笔 100%，单页 165.11 ms |
| 跨语言 HMAC 闭环（物理） | `python scripts/e2e_cross_service.py --mode inline --subject physics_high` | 16/16 PASS；taskNo=T20261210104726087；3 题、wrong/correct/half、3 条 PHYSICS_HIGH-* 引用、Markdown 5,060 字节 |
| 跨语言 HMAC 闭环（408） | `python scripts/e2e_cross_service.py --mode inline --subject cs_408` | 16/16 PASS；taskNo=T20261210104748905；3 题、wrong/correct/half、3 条 CS_408-* 引用、Markdown 4,673 字节 |
| Celery + Redis 队列闭环 | `python scripts/e2e_cross_service.py --mode celery` | 14/14 PASS；worker 实收 run_vision 任务，19.41s 完成并回调 SUCCEEDED；3 题/3 引用/2996 字节 |
| Wave 6 画像 / 打卡 / 矩阵 | `SocraticHistoryAndProfileMatrixTest` | 3/3 PASS：多轮历史、重置、跨用户 404、打卡 upsert、连续天数、跨学科矩阵 |
| Wave 6 Obsidian 双向 | `ObsidianBidirectionalSyncTest` | 3/3 PASS：星图节点/边、首次 created>0、二次同步批注保留、../evil 400、导入回填与租户隔离 |
| Wave 6 变式真批改 / 组卷 | `VariantGradingAndAdaptiveQuizTest` | 5/5 PASS：AI 85 分连续更新、wrong 自动入队幂等、本地降级、旧模式兼容、自适应组卷 |
| Wave 7 Anki / PDF | `StudyExportControllerTest` | 6/6 PASS：真实 SQLite `collection.anki2` 可 JDBC 查询、PDF 可 PDFBox 解析、含答案页数 ≥ 不含答案、跨用户隔离 |
| Wave 7 成长对比 / 热力图 | `GrowthAnalyticsControllerTest` | 7/7 PASS：多卷时间排序、accuracyRate/已攻克/顽固盲点、90 天 cells、AI coach 命中与降级、跨用户隔离 |
| Wave 7 AI 冲刺教练 | `test_growth_coach.py` | 6/6 PASS：HMAC 401、缺 exams 400、离线多情形、空历史、MockTransport、坏 JSON 降级 |
| 最终全链路验收 | `python ai-service/scripts/final_acceptance.py` | **28/28 PASS**（2026-12-15 重跑）：30 学科配置、全量卡片回跳、知识点与先修图、Wave 6 全链路、学科对话双模式与引用闭合、Anki 77 notes/77 cards、PDF 48,035 bytes、5 份试卷成长对比、90 天热力图 26 events；报告 `docs/FINAL_ACCEPTANCE_REPORT.md` |
| 前端浏览器真实登录 E2E | Vite `5173` + demo `8080` | 登录 demo/demo1234：看板显示多学科知识包；`/task/4` 点击 `[CHK-0037]` 抽屉显示知识卡原文；`/profile` 五维雷达与 Obsidian 工作室渲染正常 |
| 代码卫生 | `python scripts/audit_hygiene.py` | 扫描 296 文件，待办标记=0，修复标记=0，硬编码密钥=0 |
| Compose 校验 | `docker compose -f deploy/docker-compose.yml config --quiet` | 完整版与 lite 版均通过 |
| Compose 健康检查门禁 | `docker compose -p zhiyueverify up -d`（沿用既有数据卷） | mysql/redis/ai-api/backend/frontend 全部 healthy 后才拉起上游；nginx 网关 `GET /api/health` 200、首页 200 |
| Compose 镜像构建 | `docker compose -f deploy/docker-compose.yml build` | 4 个服务镜像（ai-api / ai-worker / backend / frontend）全部构建成功；backend 多阶段镜像使用 Maven 阿里云镜像源 + BuildKit 依赖缓存，约 89s 完成；ai-api 容器内 FAISS/BM25 冒烟通过 |
| Docker 整栈运行（24 包时点） | fresh volume + `HTTP_PORT=18089` | 7 容器 Up；MySQL/Redis healthy；Celery worker 已连 Redis 并监听 vision/agent；`subject_config` 24 科，DB 4,357 知识点 / 38,998 卡片 / 6,294 先修边（+30/+44/+25 为 demo 演示数据）；12/12 HTTP 验收 PASS（含完整试卷流水线经 Celery 终态 PARTIAL、4 题 4 引用、1 条拒答属引用校验预期）；Windows `7998–8097` 为 Hyper-V 保留段，`8088` 绑定失败，改用 `18089` 通过。当前 registry 已扩至 28 包（4,500/40,066/6,466），seed 已同步，整栈复验待重跑 |
| 真实模型冒烟 | 一次性容器加载 `ai-service/.env` | qwen-plus 真实调用成功（model=qwen-plus）；RapidOCR 真实图片返回 provider=rapidocr/5 blocks；bge-small-zh-v1.5 ONNX（95.9 MB）随仓库与镜像交付，容器内 `OnnxEmbedder 512`、FAISS 常驻、`vectors (0,512)`、混合检索 Top3 0.86/0.82/0.81 实测通过；Hash 2048 仍为缺模型时的兜底 |
| 本地生产模式（MySQL + Redis + Celery，非 Docker，新增） | `.\start_prod.ps1 -NoBrowser` + 端到端脚本 | **8/8 PASS**：MySQL 8.4 导入 28 学科（4,530 知识点 / 40,110 卡片 / 6,491 先修边）；Redis UP；Celery worker 监听 vision/agent；真实上传任务经队列 SUCCEEDED（4 题）并落库 `parse_task` / `question`；`qwen-plus` 对话带引用；前端生产构建 200；日志 `.cache/prod/`。本行为 2026-12-12 实测口径，当前 registry 已扩至 30 包（4,556 知识点 / 40,448 卡片 / 6,462 先修边） |
| 真实运行时回归（新增） | `start_demo.ps1 -NoBrowser` 一键栈 + 临时脚本拉起 Java demo + FastAPI inline | **一键栈 15/15 PASS**：前端/后端/AI 就绪、28 学科、可校准预测（6 项 / ECE 0.024）、What-if（gain 0.306）、404/400 统一响应、真实样卷上传、快档真实任务 SUCCEEDED（4 题）、真实 `qwen-plus` 对话带引用、精档 MinerU SUCCEEDED（4 题）；另有临时脚本 22/22 PASS（含短信图形码 OCR + 注册 + 越权 404、非法 parseMode 400）。2026-12-17 复跑一键栈并追加 34 项端到端验收，34/34 PASS：三端健康、30 学科分片 30/30 加载、学科对话引用闭合、检索故障拒答、完整试卷流水线 SUCCEEDED（4 题）。期间发现并修复：Paddle 与 ONNX 同进程 OpenMP 冲突（入口设置 `KMP_DUPLICATE_LIB_OK=TRUE`）、`start_demo` 未传 `DATA_DIR` 导致任务成功但 0 题、校验消息重复字段名 |
| PaddleOCR 可选适配器 | 主 venv + PP-OCRv5 mobile | paddleocr 3.8.0 / paddlepaddle 3.3.1 已装入 `ai-service/.venv`（`pip check` 无冲突，faiss/onnxruntime 正常）；样卷 P01 识别 18 blocks、平均置信度 0.985、首轮 12.9s（含建模型），双栏 P02 14 blocks / 7.1s；Windows CPU 关闭 oneDNN 后稳定；Docker 镜像未打包 Paddle，`OCR_PROVIDER=auto/paddleocr` 时自动回退 RapidOCR；真实整卷任务（快档）已跑通 4 题 / 15 变式 |
| 精档解析 MinerU（可选） | 独立 venv + pipeline 模型 | MinerU 2.7.6（PyPI 4.x 为同名不同产品，需锁 2.x）；样卷 P01 真实解析 9 blocks、provider=mineru，首次约 100s（含模型加载），多页走 `parse_many` 单进程批量；真实任务（精档）status=SUCCEEDED、4 题；未安装或失败时精档自动回退 OCR + VLM 精读 |
| OpenAPI 契约 | YAML 解析统计 | 59 条路径 / 65 个操作 / 35 个 Schema（补齐短信验证码、可校准预测、What-if、`parseMode`、手写笔记识别与入库，以及 `pageWidth/pageHeight`、`weakPoints` 与 `dueReviewCount` 字段） |
| 许可证归档 | `python scripts/collect_licenses.py` | 19 个组件（新增 sqlite-jdbc、ZXing Core，均 Apache-2.0），`docs/licenses/` 含 INDEX 与许可证文本 |

## 二、关键闭环实测

| 闭环 | 证据 |
|---|---|
| 回调结果落库幂等 | PARTIAL→SUCCEEDED→重复终态，`doc_page/question/question_kp/question_analysis/variant_question/review_item` 计数始终 1/3/2/1/1/2 |
| 错题一键入队 | 首次 added=true，重复 added=false 且不重复插入；跨用户 questionId 返回 404 |
| 人工校对重算 | wrong 0/6 → correct 后，mastery 0.800→0.860，evidence 5.00→6.00，新增 mastery_snapshot |
| FSRS 长周期 | 连续 20 次 Easy/Again：stability∈[0.5,36500]，difficulty∈[1,10]，无 NaN/溢出 |
| 并发注册防竞态 | 10 线程同用户名/邮箱：1 成功、9 个业务错 400、库中仅 1 条 |
| PDF 上限 | 3 页 PDF 接受且 pageCount=3、mime=application/pdf；51 页 PDF 返回 400 且不落库 |
| 学科分片引用闭合 | 物理 3 条 `PHYSICS_HIGH-0216/0300/0518`、408 3 条 `CS_408-0067/0356/0506`，全部属于对应学科 chunks，违规率 0% |
| 跨学段 / 跨科目先修 | `math_high` 60 个跨学段先修点；`cs_408` 96 点 / 114 边 / 7 条跨科目边；先修 BFS 阈值 0.65、深度 3 |
| LRU 分片上限 | 加载 math_high → physics_high → cs_408 → english_high 后仅缓存 3 科，最久未用的 math_high 被淘汰 |
| Obsidian 批注无损 | 手写批注二次同步 preservedUserNotes>0、重复合并幂等；反向导入后 preview 自动回填；跨用户不可见 |
| 多轮苏格拉底持久化 | 两轮对话后历史 4 条、roundCount=2；DELETE 后归零；跨用户 GET/DELETE 均 404 |
| AI 真批改飞轮 | score=85 时 mastery 0.800→0.813；score=30 时 0.800→0.675 且 autoEnqueuedReview=true；重复提交不重复入队 |
| 自适应组卷 | count=3 返回 3 题，首项为 variant，focusKps 命中高杠杆靶点；跨用户返回 0 题 |

## 三、demo 模式端到端实测

启动：`mvn -q spring-boot:run -Dspring-boot.run.profiles=demo`

| 检查项 | 结果 |
|---|---|
| 登录 `demo / demo1234` | 成功 |
| 学科配置 `GET /api/subjects` | 7 个启用学科，stage 过滤正常 |
| 历史任务数 | 4（高中数 2 / 高中物理 1 / 计算机 408 1） |
| 今日待复习 | 6（数学 2 / 物理 2 / 408 2） |
| 学科过滤 | 任务 math_high=2、physics_high=1、cs_408=1；复习 physics=2、cs=2 |
| 掌握度过滤 | 408 学科薄弱点 4 个；物理趋势 2 条 |
| 非法学科创建任务 | HTTP 400 |
| Markdown 导出 | HTTP 200，任务 1 为 1171 字节 |

## 四、数据模型与租户隔离

- 数据表共 22 张：17 张核心业务/公共表 + `user_study_note`（Obsidian 批注回流）+ `socratic_message`（多轮对话）+ `study_plan_checkin`（7 日打卡）+ `chat_thread` / `chat_message`（AI 学科对话服务端持久化）。
- 其中 16 张用户业务表纳入 MyBatis-Plus `TENANT_TABLES`：file_record、parse_task、doc_page、question、question_kp、analysis_result、question_analysis、variant_question、mastery、mastery_snapshot、review_item、user_study_note、socratic_message、study_plan_checkin、chat_thread、chat_message。
- 跨用户读取任务、题目、变式、笔记、对话、打卡、对话会话均返回 404 或空集合，不泄露“存在但无权”的信息。

## 五、合规与安全

- 运行时依赖均为 MIT / Apache-2.0 / BSD / LGPL / MPL 等商业友好协议，未引入 GPL-3.0 与 AGPL-3.0 组件。
- `cn-math-taxonomy` 为 CC BY-NC 4.0：比赛阶段署名使用，商业交付前须替换自建语料或取得授权。
- 全仓库无硬编码真实密钥，敏感配置统一走环境变量，`.env.example` 仅保留占位符。
- 11 张核心用户表、3 张 Wave 6 表与 2 张 AI 对话持久化表全部由 MyBatis-Plus 拦截器强制 `user_id` 隔离；跨用户越权用例全部返回 404。

## 六、已知边界

1. demo 与离线评测使用 `mock_demo` OCR 适配器与本地 mock 大模型；真实 OCR / VLM / DeepSeek / qwen-plus 需在 `.env` 配置密钥后联调。
2. 30 个学科包的分片索引、subject_config、知识点、先修边与引用卡片均已全量就绪（2026-12-17 已补建高等数学 / 线性代数两个分片索引并做 30/30 加载冒烟）。
3. Docker 守护进程已在本机启动并完成完整版 / Lite 编排实测：镜像构建成功，fresh volume 下 7 容器 Up（详见上表 Docker 整栈运行行）。
4. 前端工作台（7 大视图 + 5 大核心组件 + 工程评测审计抽屉）：Vitest 32/32、TypeScript 零错误构建、实时全栈浏览器 E2E 通过。
5. 手写潦草字迹仍依赖人工校对，不承诺全自动识别。
6. 上传原图按复核需求本地留存，生产交付需配置数据保留期与访问审计。

## 七、2026-12-15 全站回归（Wave 9 · 真实账号 demo）

> 环境：MySQL 8 + Redis + SpringBoot 8080 + Vite preview 5173；账号 `demo / demo1234`（陈明远 · 高三(7)班）。

| 检查项 | 方式 | 实测结果 |
|---|---|---|
| 12 个路由页面巡检 | 真实登录后逐页加载，采集 4xx/5xx、控制台报错与横向溢出 | 网络异常 0 / 报错 0 / 横向溢出 0（/dashboard、/history、/upload、/task/1、/task/12、/review、/profile、/knowledge、/chat、/report/1、/report/12、404） |
| 原卷页图可用性 | `GET /api/tasks/{id}/pages/1/image`（raw + processed） | 7/7 返回 200：种子卷 1000×1400、真实卷 1000×1414、PDF 卷 1240×1754 |
| 题框与页图对齐 | `/task/1`、`/task/5`、`/task/12` 截图核对 | 种子卷 3 框、真实卷 4 框、PDF 卷 16 框均落在题干上，A4 卷不再整体下移约 40% |
| 种子演示卷数据 | `tools/gen_demo_pages.py` | 4 张与原卷题目逐字对应的页图（raw + processed）落盘，页图接口由 404 转为 200 |
| 报告薄弱点结构化 | `GET /api/tasks/1/analysis` | `二次函数的图象与性质 38% 权重1.30`、`函数的单调性 78% 权重1.40`，不再出现两行「核心知识点（KP）」 |
| 报告空态 | `/report/12`（16 题全未批改） | 薄弱点表格与错因归因章节均显示说明文案，不再留空白 |
| 待复习口径 | `/api/mastery/overview` vs `/api/review/today` | 全学科 11=11、`math_high` 7=7、`physics_high` 2=2 |
| 历史检索 | 搜索「物理」 | 10 → 1（demo-physics.png · 高中物理 · 2 错题），空结果显示「暂无匹配的试卷解析任务」 |
| 知识库兜底 | 空 vault / 图谱接口 500 / 节点 ≤ 4 三种情况 | 均有说明与恢复入口；拦截 500 后点「重新加载星图」恢复 17 节点 59 边 |
| 手写笔记链路 | `/api/notes/ocr` → 人工校对 → `POST /api/notes` → 知识库「我的笔记」 | 6 篇可列表与预览，公式渲染正常（单篇 20 处公式） |
| 交互回归 | 知识库 3 tab、任务详情 3 tab、复习四档评分、历史状态筛选、上传页演示卷载入、两个抽屉 | 全部正常，0 报错 |
| OpenAPI 契约 | `yaml.safe_load(docs/openapi.yaml)` | 59 路径 / 65 操作，`/api/notes` 含 get+post、`/api/notes/ocr` 存在，解析通过 |

## 八、封版结论

后端 148 项（1 跳过）、AI 服务 230 项、前端 32 项，合计 **410 项本次实测全绿**；物理与 408 跨进程 Inline HMAC 闭环各 **16/16 PASS**，Celery 队列闭环 14/14 PASS，真实运行时回归 22/22 PASS，全栈实时浏览器 E2E 已通过。Wave 6 的个人画像、Obsidian 双向同步、多轮苏格拉底、AI 变式真批改与自适应组卷均已纳入自动化回归，学科 AI 对话双模式、服务端会话持久化与引用闭合纳入最终验收，PaddleOCR（PP-OCRv5）与 MinerU 2.7.6 可选精档均完成真实样卷/样页冒烟，30 学科分片知识库、16 表租户隔离、零硬编码密钥与零告警卫生审计均已核验，具备整栈演示条件。

2026-12-15 追加全站回归（详见第七节）：12 个页面 0 网络异常 / 0 报错、原卷页图 7/7 可用、题框按页图尺寸精确对齐、报告薄弱点结构化、看板与复习页待复习条数一致（11=11）、手写笔记「识别 → 校对 → 入库 → 知识库可见」闭环通过，**无需新增已知边界**。
