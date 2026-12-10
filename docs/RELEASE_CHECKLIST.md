# 知阅启思 · 封版验证清单

> 版本：v0.3.0　验证时间：2026-12-10 10:50
> 环境：Windows 10 / JDK 21（release 17）/ Maven 3.9.14 / Python 3.11.9 / Node 20
> 平台定位：全学段·多学科通用课程文档智能研学平台（内置初中 / 高中 / 大学 7 大示范包，支持一键导入 K-12 全 11 科 4,234 知识点）

## 一、自动化验证结果

| 项目 | 命令 | 实测结果 |
|---|---|---|
| 后端单元与集成测试 | `mvn -f zhiyue-qisi/backend/pom.xml test` | 21 个测试类，62 项，Failures 0，Errors 0；BUILD SUCCESS |
| AI 服务测试 | `cd ai-service; python -m pytest tests/ -v` | 82 passed |
| 前端单元测试与生产构建 | `npm test && npm run build`（`frontend/`） | 总指挥验收实测：Vitest 4 文件 **17/17 passed**；`vue-tsc --noEmit && vite build` 0 错误 |
| 多学科全栈真机浏览器 E2E | `http://127.0.0.1:5173` + SpringBoot `demo`（`1440×900`） | **8/8 步 PASS**（登录鉴权、`GET /api/subjects`、7 科知识包抽屉、`cs_408`/`physics_high` 实时切换、`/task/4` `[CHK-0037]` 引用回跳与 KaTeX），0 Console Error、0 HTTP 4xx/5xx |
| 7 学科示范包知识点 | `python scripts/import_taxonomy.py --multi-subject` | 7 包合计 1,364 知识点（初中数学 315 / 高中数学 271 / 物理 177 / 化学 102 / 英语 259 / 语文 144 / 计算机 408 96） |
| 知识卡片规模 | `python scripts/generate_cards.py --multi-subject` | 8,184 条卡片，definition/method/pitfall/example 全覆盖 |
| 分片 FAISS 索引 | `python scripts/build_index.py --multi-subject` | 7 包全部 faiss=True，2048 维，索引文件合计 63.94 MB |
| 多学科召回延迟 | `python scripts/bench_faiss.py --multi-subject --report docs/EVAL_REPORT.md` | 每科 200 轮：FAISS P50 0.0580–0.3083 ms，P95 0.0934–0.5851 ms；LRU≤3 最坏常驻 39.61 MB |
| 七类指标 | `python scripts/run_eval.py` | 切分 100%、红笔 100%、Top-3 97.73%、Top-5 100%、双校验违规率 0.00%、拒答率 9.09%、P95 4.367 ms |
| 多形态试卷批量回归 | `python scripts/generate_sample_papers.py` + `run_vision_batch_eval.py` | 10 份/12 页，透视与光照稳定率 100%，页眉脱敏覆盖率 100%，单双栏 100%，红笔 100%，黑白降级 100%，单页 195.33 ms |
| 多页 PDF 回归 | `python scripts/eval_multipage_pdf.py` | 3 份/9 页，页数解析 100%，pageRange 6/6，切分与红笔 100%，单页 165.11 ms |
| 跨语言 HMAC 闭环（物理） | `python scripts/e2e_cross_service.py --mode inline --subject physics_high` | 16/16 PASS；taskNo=T20261210104726087；3 题、wrong/correct/half、3 条 PHYSICS_HIGH-* 引用、Markdown 5,060 字节 |
| 跨语言 HMAC 闭环（408） | `python scripts/e2e_cross_service.py --mode inline --subject cs_408` | 16/16 PASS；taskNo=T20261210104748905；3 题、wrong/correct/half、3 条 CS_408-* 引用、Markdown 4,673 字节 |
| Celery + Redis 队列闭环 | `python scripts/e2e_cross_service.py --mode celery` | 14/14 PASS；worker 实收 run_vision 任务，19.41s 完成并回调 SUCCEEDED；3 题/3 引用/2996 字节 |
| 代码卫生 | `python scripts/audit_hygiene.py` | 扫描 196 文件，TODO=0，FIXME=0，硬编码密钥=0 |
| Compose 校验 | `docker compose -f deploy/docker-compose.yml config --quiet` | 完整版与 lite 版均通过 |
| OpenAPI 契约 | YAML 解析统计 | 28 条路径 / 30 个操作（27 个对外 + 3 个内部） |
| 许可证归档 | `python scripts/collect_licenses.py` | 17 个组件，`docs/licenses/` 含 INDEX 与许可证文本 |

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

## 四、合规与安全

- 运行时依赖均为 MIT / Apache-2.0 / BSD / LGPL / MPL 等商业友好协议，未引入 GPL-3.0 与 AGPL-3.0 组件。
- `cn-math-taxonomy` 为 CC BY-NC 4.0：比赛阶段署名使用，商业交付前须替换自建语料或取得授权。
- 全仓库无硬编码真实密钥，敏感配置统一走环境变量，`.env.example` 仅保留占位符。
- 11 张用户业务表全部由 MyBatis-Plus 拦截器强制 `user_id` 隔离；跨用户越权用例全部返回 404。

## 五、已知边界

1. demo 与离线评测使用 `mock_demo` OCR 适配器与本地 mock 大模型；真实 OCR / VLM / DeepSeek 需在 `.env` 配置密钥后联调。
2. 7 大示范包已预构建分片索引；K-12 全 11 科 4,234 点可通过 `import_taxonomy.py --all-k12` 一键导入，但未全部预构建索引。
3. Docker 守护进程在本机未启动，镜像构建与容器运行未实测；Compose 配置已通过语法与依赖校验。
4. 前端工作台（7 大视图 + 6 大核心组件含 7 科知识包抽屉与工程评测审计抽屉）由总指挥实现并验收：Vitest 17/17、TypeScript 零错误构建、多学科实时全栈浏览器 E2E 8/8 通过（0 Console Error、0 HTTP 4xx/5xx）。
5. 手写潦草字迹仍依赖人工校对，不承诺全自动识别。
6. 上传原图按复核需求本地留存，生产交付需配置数据保留期与访问审计。

## 六、封版结论

后端 21 个测试类 62 项、AI 服务 82 项、前端 Vitest 17 项，三端合计 **161/161 项自动化回归全绿**；物理与 408 跨进程 Inline HMAC 闭环各 **16/16 PASS**，Celery 队列闭环 14/14 PASS，多学科全栈实时浏览器 E2E **8/8 PASS**（0 控制台错误、0 4xx/5xx）。7 学科分片知识库、跨学段先修回溯、零硬编码密钥与零 TODO/FIXME 均已核验，具备演示录制与答辩条件。
