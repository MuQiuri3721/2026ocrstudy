# 知阅启思 · 封版验证清单

> 版本：v0.2.0　验证时间：2026-12-10 03:05
> 环境：Windows 10 / JDK 21（release 17）/ Maven 3.9.14 / Python 3.11.9 / Node 20

## 一、自动化验证结果

| 项目 | 命令 | 实测结果 |
|---|---|---|
| 后端单元与集成测试 | `mvn -f zhiyue-qisi/backend/pom.xml test` | 20 个测试类，57 项，Failures 0，Errors 0；BUILD SUCCESS |
| AI 服务测试 | `python -m pytest zhiyue-qisi/ai-service/tests/ -q` | 70 passed |
| 前端单元测试与生产构建 | `npm test && npm run build`（`frontend/`） | Vitest 4 文件 16/16 passed；`vue-tsc --noEmit && vite build` 0 错误 |
| 全栈实时联调浏览器 E2E | SpringBoot `demo`（8080）+ Vite（5173）`1440×900` | 登录/看板/审计抽屉/台账/归因台入队/FSRS 复习 5/5 PASS；0 console error；0 HTTP 4xx/5xx |
| 知识库规模 | `python scripts/import_taxonomy.py` | 271 个高中数学知识点 |
| 知识卡片规模 | `python scripts/generate_cards.py` | 1626 条卡片，definition/method/pitfall/example 全覆盖 |
| FAISS 索引 | `python scripts/build_index.py` | chunks=1626 dim=2048 faiss=True，索引约 12.7 MiB |
| 召回延迟 | `python scripts/bench_faiss.py --rounds 200` | INDEX_P50=0.2989ms，INDEX_P95=0.7697ms |
| 七类指标 | `python scripts/run_eval.py` | 切分 100%、红笔 100%、Top-3 97.73%、Top-5 100%、双校验违规率 0.00%、拒答率 9.09%、P95 4.367ms |
| 多形态试卷批量回归 | `python scripts/generate_sample_papers.py` + `run_vision_batch_eval.py` | 10 份/12 页，透视与光照稳定率 100%，页眉脱敏覆盖率 100%，单双栏 100%，红笔 100%，黑白降级 100%，单页 195.33ms |
| 多页 PDF 回归 | `python scripts/eval_multipage_pdf.py` | 3 份/9 页，页数解析 100%，pageRange 6/6，切分与红笔 100%，单页 165.11ms |
| 跨语言 HMAC 闭环 | `python scripts/e2e_cross_service.py` | 14/14 PASS；终态落库 3 题、红笔 wrong/correct/half、自动入队 2→4、手动入队幂等 totalDue=5、3 条真实 CHK- 引用、Markdown 2996 字节 |
| Celery + Redis 队列闭环 | `python scripts/e2e_cross_service.py --mode celery` | 14/14 PASS；worker 实收 run_vision 任务，19.41s 完成并回调 SUCCEEDED；3 题/3 引用/2996 字节 |
| 代码卫生 | `python scripts/audit_hygiene.py` | 扫描 187 文件，TODO=0，FIXME=0，硬编码密钥=0 |
| Compose 校验 | `docker compose -f deploy/docker-compose.yml config --quiet` | 完整版与 lite 版均通过 |
| OpenAPI 契约 | YAML 解析统计 | 27 条路径 / 29 个操作（26 个对外 + 3 个内部） |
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

## 三、demo 模式端到端实测

启动：`mvn -q spring-boot:run -Dspring-boot.run.profiles=demo`

| 检查项 | 结果 |
|---|---|
| 登录 `demo / demo1234` | 成功 |
| 历史任务数 | 2 |
| 今日待复习 | 2 |
| 题目列表（任务 1） | 3 道 |
| Markdown 导出 | HTTP 200，1171 字节 |

## 四、合规与安全

- 运行时依赖均为 MIT / Apache-2.0 / BSD / LGPL / MPL 等商业友好协议，未引入 GPL-3.0 与 AGPL-3.0 组件。
- `cn-math-taxonomy` 为 CC BY-NC 4.0：比赛阶段署名使用，商业交付前须替换自建语料或取得授权。
- 全仓库无硬编码真实密钥，敏感配置统一走环境变量，`.env.example` 仅保留占位符。
- 11 张用户业务表全部由 MyBatis-Plus 拦截器强制 `user_id` 隔离；跨用户越权用例全部返回 404。

## 五、已知边界

1. demo 与离线评测使用 `mock_demo` OCR 适配器与本地 mock 大模型；真实 OCR / VLM / DeepSeek 需在 `.env` 配置密钥后联调。
2. Docker 守护进程在本机未启动，镜像构建与容器运行未实测；Compose 配置已通过语法与依赖校验。
3. 前端工作台（7 大视图 + 5 大核心组件 + 工程评测审计抽屉）已由总指挥完成实现，通过 Vitest 16/16 单测、TypeScript 零错误构建与实时全栈浏览器 E2E 验收。
4. 手写潦草字迹仍依赖人工校对，不承诺全自动识别。
5. 上传原图按复核需求本地留存，生产交付需配置数据保留期与访问审计。

## 六、封版结论

后端、AI 服务、前端、知识库、评测与部署配置均通过当前可执行的全部验证（**143 项自动化测试全绿**：后端 57 + AI 70 + 前端 16，外加跨语言 Inline/Celery 14/14 闭环与全栈实时浏览器 E2E 通过）；在配置真实密钥并启动 Docker 后，即可进入真实材料联调与演示录制阶段。
