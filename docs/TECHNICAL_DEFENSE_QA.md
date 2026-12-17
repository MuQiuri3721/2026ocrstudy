# 知阅启思 · 答辩技术问答白皮书

> 面向软件创新大赛专家评委的 24 个深度问答。
> 数据截止：2026-12-12 13:15（所有数字均来自本仓库脚本实跑，可复现）。
> 当前自动化基线：后端 148 项（1 跳过）、AI 服务 230 项、前端 32 项，合计 410 项测试全绿；覆盖率门禁 Java LINE 83.01% / BRANCH 38.44%、AI 86.49%；OpenAPI 59 条路径 / 65 个操作。
> 平台定位：全学段·多学科通用课程文档智能研学平台（内置小学 / 初中 / 高中 / 大学 30 个学科包，4,556 知识点，演示库与知识图谱全量入库）。

## Q1. 为什么采用 Java SpringBoot + Python FastAPI 跨进程 HTTP + HMAC，而不是同进程或 JNI？

**结论：** 让两套生态各自做擅长的事，再用最小契约边界耦合。

- Java 侧承担鉴权、事务、租户隔离与 8 态任务编排，入口见 `zhiyue-qisi/backend/src/main/java/com/zhiyue/controller/TaskController.java`；Python 侧承担 OpenCV、PDF 渲染、FAISS 与 LLM 调用，入口见 `zhiyue-qisi/ai-service/app/api/internal.py`。
- 跨语言只保留 HTTP 一条通道：Java 投递任务在 `backend/src/main/java/com/zhiyue/service/AiClient.java`，Python 回调同一套 HMAC 契约，算法在 `ai-service/app/core/security.py`：`X-Sign = HMAC-SHA256(timestamp + "\n" + raw_body, INTERNAL_SIGN_SECRET)`，时间窗 ±300 秒，并透传 `X-Trace-Id`。
- Java 使用 `SimpleClientHttpRequestFactory`（HTTP/1.1）与 `ByteArrayResource` 保留原始字节，避免 JDK HttpClient 的 h2c 升级导致 FastAPI 拒收请求体；该问题已在 T014 实跑中暴露并修复。
- 实测：`python ai-service/scripts/e2e_cross_service.py --mode inline --subject physics_high` 与 `--subject cs_408` 均 16/16 PASS，真实拉起 Java + Python；物理任务 `T20261210104726087`、408 任务 `T20261210104748905` 从登录、上传、HMAC 投递、分片检索、回调到 SUCCEEDED 全程打通，终态落库 3 道题、红笔 wrong/correct/half、错题自动入复习队列、引用 chunk_code 全部归属对应学科分片（`PHYSICS_HIGH-*` / `CS_408-*`）、Markdown 5,060 / 4,673 字节（报告 `zhiyue-qisi/docs/E2E_CROSS_SERVICE_REPORT.md`）。
- Celery 真实队列验证：`--mode celery` 14/14 PASS，Redis worker 实收 `run_vision` 任务并在 19.41s 内回调 SUCCEEDED（任务 `T20261210034843162`，报告 `docs/E2E_CELERY_MODE_REPORT.md`）。
- 代价边界：多一次本机 HTTP 跳转（毫秒级），因此任务链设计为异步状态机，前端不阻塞等待 Python。

## Q2. 为什么选用 MariaDB Connector/J 与 pypdfium2，而不是 MySQL Connector/J 与 PyMuPDF？

**结论：** 规避 GPL / AGPL 传染性许可，保证商业交付可控。

- MySQL Connector/J 为 GPLv2；项目改用 MariaDB Connector/J（LGPL-2.1），依赖声明在 `zhiyue-qisi/backend/pom.xml`，驱动与 URL 配置在 `backend/src/main/resources/application.yml`。
- PyMuPDF 为 AGPL-3.0；PDF 渲染改用 pypdfium2（Apache-2.0 / BSD-3-Clause），文本层用 pypdf，实现在 `ai-service/app/pipelines/pdf_loader.py`。
- 合规证据：`python ai-service/scripts/collect_licenses.py` 归档 17 个组件到 `zhiyue-qisi/docs/licenses/`，`INDEX.md` 明确登记 MariaDB、PDFBox、pypdfium2 等许可证；未引入 GPL-3.0 与 AGPL-3.0。
- 唯一需要署名的是 CC BY-NC 4.0 的 `cn-math-taxonomy` 知识点体系（比赛阶段合规使用，商业交付前替换自建语料），已在许可证索引中登记。

## Q3. 8 GB 单机 Lite 部署如何控制内存？

**结论：** 每个组件都设置硬上限，且不把大模型搬进本机。

- MySQL：`--innodb-buffer-pool-size=128M`、`--performance-schema=OFF`；Redis：`--maxmemory 256mb --maxmemory-policy allkeys-lru`；Celery worker：`-c 1 --pool=solo`，单任务串行，避免多进程复制模型内存。配置见 `zhiyue-qisi/deploy/docker-compose.lite.yml`。
- 检索侧使用 30 个学科分片包，共 40,448 张卡片 × 512 维 float32（bge-small-zh-v1.5 ONNX）；运行期 `MultiSubjectRetriever` 按 `subject` 懒加载并设 LRU 上限 3，最坏常驻 FAISS 索引约 19.63 MB（30 包索引合计 79.00 MB），见 `ai-service/app/rag/retriever.py` 与 `docs/EVAL_REPORT.md` 第六章。
- OCR 与 LLM 通过外部 API 或离线 mock 接入（`ai-service/app/pipelines/ocr_adapter.py`、`ai-service/app/llm/client.py`），不在 8 GB 机器上加载 7B 级本地模型；bge-small-zh-v1.5 ONNX（512 维，CLS pooling）随仓库内置并默认启用，也可用 `EMBEDDING_MODEL_PATH` / `EMBEDDING_TOKENIZER_PATH` 覆盖，tokenizer 截断 512 token，加载失败自动降级为确定性哈希向量；分片加载时会校验向量维度与当前嵌入器维度一致，杜绝混用不同模型构建的索引。
- 演示模式进一步退化为 H2 内存库 + 单进程 FastAPI（`INLINE_EXEC_MODE=true`），无需 Redis 与 MySQL，见 `zhiyue-qisi/docs/DEMO_SCRIPT.md` 方式 A。

## Q4. 三层防幻觉引用校验如何把引用越界率从 4.55% 降到 0%？

**结论：** 规则闭合、语义支撑、失败拒答，三层缺一不可。

- 第一层 `ai-service/app/llm/citation_guard.py`：校验每条 claim 引用的 `chunk_code` 必须属于本次真实召回集合，伪造 ID 直接判违规。
- 第二层 `ai-service/app/llm/guard.py::semantic_support`：用本地 embedding 计算 claim 与所引原文余弦相似度，低于 0.45 判定弱支撑。
- 第三层 `analyze_with_guard`：失败重试一次，二次仍失败则拒答，不向学生输出不可信结论。
- 实测（`zhiyue-qisi/docs/EVAL_REPORT.md` 第二、三章，60 题基准集）：基线引用违规率 4.55%，开启双校验后 0.00%；拒答率 9.09%，与对抗样本占比一致；Top-3 知识点召回 97.73%，Top-5 97.73%。
- 交叉验证：多学科跨进程 E2E 中，物理与 408 各 3 道题全部落库 `claimsJson` 与真实分片引用（`PHYSICS_HIGH-*`、`CS_408-*`），且引用集合严格属于对应学科 chunks，说明链路不是只写了状态。

## Q5. 为什么掌握度与先修回溯用确定性公式 / BFS，而不是让 LLM 直接给分？

**结论：** 分数必须可复现、可解释、可审计，LLM 只负责解释不负责算分。

- 联想侧公式在 `ai-service/app/rag/mastery.py`：单次得分按难度权重 `d∈{0.8,1.0,1.2}` 加权；首次用贝叶斯先验平滑 `(score·Δe + 1.0×0.5)/(Δe+1.0)`，之后用 `0.3×score + 0.7×previous` 指数融合；证据量 ≥2 才标记 `sufficient`。
- 后端人工校对后的重算在 `backend/src/main/java/com/zhiyue/service/QuestionService.java::recalculateMastery`，与上述公式同源，并写入 `mastery_snapshot`（before/after/exam_score/task_id）。
- 先修回溯在 `ai-service/app/rag/prerequisite.py::trace_root_causes`：按先修图 BFS，阈值 0.65、最大深度 3，结果稳定可复现。
- 多学科：先修图随学科分片独立加载；`math_high` 含 60 个跨学段先修点（指向初中数学），`cs_408` 含 7 条跨科目先修边（如操作系统 → 数据结构 / 计算机组成）。BFS 只在先修图内回溯，不会把其他学科的 chunk 混入引用集合。
- 测试证据：`MasteryOverviewTest`、`ReviewEnqueueAndRecalcTest`；后者实测 wrong 0/6 被人工改为 correct 后，原掌握度 0.800 → 0.860，证据 5.00 → 6.00，并新增一条快照。

## Q6. 学生页眉 PII 脱敏与 EXIF 剥离的边界在哪里？

**结论：** 进入外部 OCR/VLM 前必须脱敏；原图仅本地留档用于复核。

- 页眉/密封线遮盖在 `ai-service/app/pipelines/preprocess.py::mask_pii`：默认遮盖顶部 8% 与右侧 3%，返回 `processed`（本地分析用）与 `masked`（外呼 API 用）两份图。
- 实测：T015 的 10 份合成试卷中，页眉与密封线区域 72,140 个暗色像素 100% 被遮盖（`docs/EVAL_REPORT.md` 第四章）。
- EXIF 剥离在 `backend/src/main/java/com/zhiyue/service/StorageService.java`：所有图片经 ImageIO 重编码；同时按 Orientation 旋正，避免手机竖拍图变横。E2E 上传带伪造 `EXIF_FAKE_MARKER` 的 PNG，落盘后标记消失且仍为合法 PNG（5473 字节）。
- 边界说明：上传原图仍保存在本地上传目录，供教师复核与重新解析；生产交付需按学校数据保留策略配置定期清理与访问审计，这是当前演示版的已知边界，不对外宣称“全链路匿名化”。

## Q7. MyBatis-Plus 11 表白名单租户隔离是怎么做的？

**结论：** SQL 层强制注入 `user_id`，不依赖每个开发者手写 where 条件。

- 16 张用户业务表在 `backend/src/main/java/com/zhiyue/config/MybatisPlusConfig.java` 的 `TENANT_TABLES` 中显式登记：file_record、parse_task、doc_page、question、question_kp、analysis_result、question_analysis、variant_question、mastery、mastery_snapshot、review_item、user_study_note、socratic_message、study_plan_checkin、chat_thread、chat_message。
- `TenantLineInnerInterceptor` 从 `UserContext` 取当前 userId，自动追加 `user_id = ?`；`sys_user`、`knowledge_point` 等公共表通过 `ignoreTable` 排除。
- 内部回调、定时任务等无用户上下文场景通过 `UserContext.ignoreTenant(...)` 显式逃生，调用点必须自行保证条件正确；本次回调落库使用 JdbcTemplate 并显式传入任务归属 userId。
- 测试证据：`TenantIsolationTest`、`SecurityAndResilienceTest`；跨用户读取/修改题目、任务、复习条目均返回 404，不泄露“存在但无权”的信息。

## Q8. FSRS 复习算法如何保证长周期数值稳定？

**结论：** 上下界 + 非有限值防御 + 到期时间封顶。

- `backend/src/main/java/com/zhiyue/service/FsrsService.java` 定义 `MIN_STABILITY=0.5`、`MAX_STABILITY_DAYS=36500`（100 年）、difficulty 限制在 [1,10]，并对 `Double.isFinite` 做兜底。
- 若不做上限，连续 Easy 会使 stability 按 3 倍指数增长，20 次即约 8×10^9 天，`due_at` 会超出 MySQL DATETIME 的 9999 年上限；封顶后最长 100 年，既符合学习科学预期，也保证数据库可写。
- 测试证据：`FsrsServiceTest` 新增连续 20 次 Easy 与 20 次 Again 用例，断言 stability 有界、difficulty∈[1,10]、dueAt 合法、无 NaN/溢出；`review_item` 列类型 DECIMAL(8,3)/DECIMAL(6,3) 与之匹配。
- 产品边界：当前是 FSRS 思想的轻量确定性实现，不是完整 FSRS-5 参数拟合；优势是可解释、可测试，后续可在不改变接口的前提下替换参数模型。

## Q9. 人工校对如何留存 original_* 并触发掌握度重算？

**结论：** 首改即冻结原始 OCR 结果，之后只更新当前值；分数或批改变化触发同事务重算。

- `QuestionService.update`：首次 PATCH 时若 `original_stem` / `original_answer` 为空，先写入原始 OCR 文本，再更新 `stem` / `answer_text`，后续编辑不再覆盖原值。
- 只改 `markType` 未传 score 时，按 correct=满分、half=半分、wrong=0 推导当前得分，避免“改正了批改但分数没动”的不一致。
- 任一变化都会重算该题关联知识点：更新 `mastery` 并插入一条 `mastery_snapshot`，供 `/api/mastery/trend` 实时反映校对结果。
- 测试证据：`ReviewEnqueueAndRecalcTest.markTypeCorrectionRecalculatesMasteryAndWritesSnapshot` 实测 0.800→0.860、快照 before/after/exam_score 全部正确；契约同步在 `zhiyue-qisi/docs/openapi.yaml` 的 `PATCH /api/questions/{id}`。

## Q10. 现场断网答辩的兜底方案是什么？

**结论：** 一条命令退回全本地 H2 + mock 适配器，不依赖任何外部 API。

- `zhiyue-qisi/docs/DEMO_SCRIPT.md` 方式 A：`SPRING_PROFILES_ACTIVE=demo` 启动，H2 内存库自动加载 `schema-demo-h2.sql` 与 `deploy/seed_demo.sql`，账号 `demo/demo1234`。
- `OCR_PROVIDER=mock_demo` 时 Mock 适配器按 `payload.subject` 返回各学科各自的 3 道演示题（内置 7 科模板 + 其余 17 科从 taxonomy 诊断题自动提取）；`LLM_API_KEY` 为空时 `LlmClient` 自动走离线 mock；`INLINE_EXEC_MODE=true` 时 FastAPI 不依赖 Redis，直接后台线程跑编排并回调 Java。
- 实测：T024 的 `e2e_cross_service.py --subject physics_high` 与 `--subject cs_408` 在 18000/18080 临时端口各 16/16 PASS，无外网访问；终态 3 题、红笔 wrong/correct/half、复习队列 2→4、Markdown 5,060 / 4,673 字节。
- 运维兜底：提前准备演示录屏与接口截图；Docker 镜像需联网拉取，若现场无网则使用方式 A，不依赖容器。该边界已写入 `docs/RELEASE_CHECKLIST.md`。

## Q11. 8 态任务状态机与幂等回调如何防止重复与乱序？

**结论：** 状态秩比较 + retryCount + 数据库唯一键 + 事务内幂等 upsert，四道闸门。

- `backend/src/main/java/com/zhiyue/service/TaskStatusMachine.java` 定义 CREATED/QUEUED/PARSING/RETRIEVING/GENERATING/SUCCEEDED/FAILED/PARTIAL 与秩；回调在 `InternalCallbackController` 中先比较 `retryCount`，同轮次只允许状态秩前进，重复或回退返回 `applied=false`。
- FAILED 会写 `task_dead_letter` 并保留 `X-Trace-Id`；成功/部分成功回调携带 `result` 时，`CallbackPersistenceService` 在 `@Transactional` 内对 `doc_page`、`question`、`question_kp`、`analysis_result`、`question_analysis`、`variant_question` 做“先查后插/更新”，错题按 `(user_id, question_id)` 幂等入 `review_item`。
- 持久化在状态更新之前执行：若落库失败，回调返回 400 且任务状态尚未推进，Python 重试不会被“已完成”去重误伤。
- 测试证据：`CallbackIdempotencyTest`（重复/前进/死信/坏签名）+ `CallbackResultPersistenceTest`（PARTIAL→SUCCEEDED→重复终态，题目/引用/变式/复习条目计数始终不变）。

## Q12. 50 页 PDF 上限与多页切片如何验证？

**结论：** 上传层硬限制 + 渲染层页码范围 + 端到端切片回归三处同时验证。

- 上传层 `StorageService`：`MAX_PAGES=50`，PDFBox 读取页数，超限删除临时文件并返回 HTTP 400；`PdfMultiPageUploadTest` 实测 3 页 PDF 返回 `pageCount=3` 且 `mime=application/pdf`，51 页 PDF 被 400 拒绝且不落 `file_record`。
- 渲染层 `ai-service/app/pipelines/pdf_loader.py`：pypdfium2 渲染、pypdf 提取文本层，`parse_page_range` 支持 `1-3,5` 形式。
- 批量回归 `ai-service/scripts/eval_multipage_pdf.py`：3 份 PDF（2/3/4 页）共 9 页，pypdf 与 pypdfium2 页数解析 100%，`1-2`/`2-3` 共 6 次切片页码序列 100% 正确，逐页双栏切分与红笔识别均 100%，含解码与预处理的单页平均耗时 165.11 ms（`docs/EVAL_REPORT.md` 第五章）。

## Q13. FAISS 亚毫秒召回是如何实现的，实测多少？

**结论：** 小规模知识库用精确内积索引，稳定且无需调参。

- `ai-service/scripts/build_index.py --multi-subject` 将 30 包共 40,448 张卡片编码为归一化向量（默认 bge-small-zh-v1.5 ONNX 512 维，缺模型时降级 Hashing 2048 维），逐科写入 `data/knowledge/subjects/<code>/index/{faiss.index,vectors.npy}`；检索用 `IndexFlatIP`，余弦相似度即内积，无近似误差。查询侧追加 bge 官方检索指令（`encode_query`），文档侧保持原文编码。
- 实测 `python ai-service/scripts/bench_faiss.py --multi-subject --report docs/EVAL_REPORT.md`：24 科各跑 200 轮，单科 FAISS P50 0.0928–0.5612 ms、P95 0.2053–1.4601 ms，最大 P95 仍低于 2 ms；端到端（含 ONNX 在线编码）P95 9.85–15.30 ms。
- 混合检索：在向量全量余弦分上叠加 NumPy 向量化倒排 BM25（中文二元组 + ASCII 单词/数字），融合分取 `max(cos, 0.7·cos + 0.3·BM25_norm)`；稀有术语可借关键词分逆袭，同时融合分不低于原余弦分，0.20 召回阈值语义不变。离线流水线与苏格拉底接口默认启用，单测覆盖稀有词逆袭、学科隔离、LRU 与确定性。实测 24 科各 200 轮，混合检索 P95 11.57–18.70 ms（含在线编码），自查询 Recall@5 与纯向量同为 100%。
- 降级策略：默认自动发现仓库内置 `ai-service/models/bge-small-zh-v1.5/{model.onnx,tokenizer.json}`，也可用 `EMBEDDING_MODEL_PATH` / `EMBEDDING_TOKENIZER_PATH` 覆盖；tokenizer 截断 512，CLS pooling 且查询侧加官方检索指令；文件缺失或加载失败时回退确定性字符 n-gram 哈希向量（2048 维），保证离线测试与演示可复现。
- 扩展边界：`IndexFlatIP` 适合万级以内知识点；30 包分片与 LRU ≤ 3 下，FAISS 索引文件最大三片合计 19.63 MB，附加 FAISS 后释放 NumPy 向量副本，实测最大三片进程增量约 67.3 MB（含 BM25/卡片；ONNX 会话另约 128 MB，整进程约 238.5 MB）。若扩展到百万级题库需换 IVF/HNSW，但当前 4,556 个知识点、40,448 张卡片不构成瓶颈。

## Q14. 任务幂等键为什么必须包含 page_range 与 pipeline_version？

**结论：** 同一文件的不同页码范围、不同解析管线版本是不同业务请求，不能互相复用。

- `TaskService.create` 的幂等键为 `sha256(file.sha256 : userId : subject : pageRange : pipelineVersion)`，并对同一键做分段锁 + 查重，见 `backend/src/main/java/com/zhiyue/service/TaskService.java`。
- 只含文件哈希会导致“先解析 1-3 页、再想解析 4-6 页”被误判为重复任务；只含文件+页码则管线升级后无法重建结果。
- 失败任务不参与幂等复用（查询时排除 FAILED），允许用户重试；重试/重分析走独立入口并沿用同一状态机。
- 测试证据：`TaskFlowMockMvcTest` 覆盖创建、上传魔数校验、重试守卫与越权读取；幂等键本身由 `TaskService.create` 的分段锁 + 查重实现，回调侧幂等由 `CallbackIdempotencyTest` 与 `CallbackResultPersistenceTest` 覆盖。

## Q15. 开源合规与代码卫生如何持续保障？

**结论：** 脚本化审计 + 测试门禁 + 文档登记，三项都在仓库里可复跑。

- 许可证：`python ai-service/scripts/collect_licenses.py` 归档 17 个组件到 `docs/licenses/`；`INDEX.md` 逐项登记版本与协议；明确未引入 GPL-3.0 / AGPL-3.0。
- 卫生：`python ai-service/scripts/audit_hygiene.py` 当前扫描 243 个文件，待办标记 0、修复标记 0、硬编码密钥 0；敏感配置全部走环境变量，`.env.example` 只有占位符。
- 回归：`mvn -f zhiyue-qisi/backend/pom.xml test` 148 项全绿（1 跳过），JaCoCo LINE 83.01% / BRANCH 38.44% 通过 80% / 28% 门禁；`cd ai-service; python -m pytest -q` 230 项全绿，pytest-cov 86.49% 通过 85% 门禁；合计 410 项，无失败。
- 跨进程：物理与 408 的 Inline HMAC 闭环各 16/16 PASS，报告见 `docs/E2E_CROSS_SERVICE_REPORT.md`。
- 部署：`docker compose -f deploy/docker-compose.yml config --quiet` 与 lite 版均通过；4 个镜像构建成功、7 容器整栈实测通过，AI 容器内 OnnxEmbedder 512 + FAISS 冒烟通过；前端由总指挥独立验收，不在本白皮书范围。

## Q16. 多学科分片知识库如何组织？LRU ≤ 3 的内存上限是怎么实现的？

**结论：** 学科是数据分片与配置项，不是代码分支；按需加载 + 有界 LRU，控制常驻内存。

- 目录结构：`data/knowledge/subjects/<code>/` 下放 `taxonomy.json`（知识点与先修边）、`chunks.json`（四类卡片）、`index/{vectors.npy,faiss.index,bench.json}`；`registry.json` 登记 7 个示范包的名称、学段、知识点数、卡片数、边数、索引体积与 P50/P95。
- 检索层 `ai-service/app/rag/retriever.py`：`MultiSubjectRetriever` 用 `OrderedDict` 实现 LRU，上限 3；首次访问某学科时才加载 chunks + vectors + FAISS，淘汰最久未用分片；`RLock` 保证并发安全，默认 `subject=math_high` 保持旧调用兼容。
- 编排层 `ai-service/app/pipelines/orchestrator.py`：读取 `payload.subject` 选择分片与学科演示题模板，提示词注入学科标签；三层引用校验、先修 BFS 与回调结构对所有学科完全复用，回调新增 `subject/subjectLabel`。
- 配置层：`subject_config` 表与公开接口 `GET /api/subjects?stage=` 提供学科元数据；任务、掌握度、复习接口均支持 `?subject=` 过滤，创建任务时校验学科已启用。
- 实测：30 包合计 4,556 知识点 / 40,448 卡片 / 6,462 先修边；单科 FAISS P95 最大 1.4601 ms；LRU 上限 3 时最坏常驻索引约 19.63 MB（`docs/EVAL_REPORT.md` 第六章）。测试覆盖 4 学科端到端编排与「加载 4 科后仅缓存 3 科」的 LRU 淘汰。
- 扩展方式：`import_taxonomy.py --all-k12` 导入 K-12 全 11 科（30 包共 4,556 点），`generate_cards.py --multi-subject` 与 `build_index.py --multi-subject` 重建卡片与索引，无需改业务代码；`deploy/seed_knowledge_full.sql` 会把全部知识点、先修边与卡片同步入库。

## Q17. 跨学段 / 跨科目先修回溯如何实现？为什么不跨学科混检？

**结论：** 先修图随学科分片独立维护，BFS 只沿图回溯；检索与引用仍严格限定在当次学科分片内。

- 知识点自带 `prerequisites` 列表：`math_high` 有 60 个跨学段先修点指向初中数学；原创 `cs_408` 在数据结构、计算机组成、操作系统、网络之间维护 7 条跨科目先修边（如操作系统页表 → 数据结构树 / 组成原理存储层次）。
- 编排时对 wrong / half / 拒答题调用 `trace_root_causes`：阈值 0.65、最大深度 3，未观测知识点使用中性先验 0.5，结果写入 `rootCauseChain` 随回调落库并在 Markdown 导出中展示。
- 不跨学科混检的原因：引用校验要求 chunk_code 必须闭合于本次召回集合，若把初中数学卡片混入高中物理召回池，会破坏「引用可追溯」的边界；正确做法是通过先修图的边表达跨学段关系，而不是放宽检索范围。
- 测试证据：`test_multi_subject_kb.py` 断言 `math_high` 跨学段先修 60 点、`cs_408` 96 点 / 114 边 / 7 条跨科边；`test_multi_subject_pipeline.py` 断言四学科逐题 `kpCode` 与引用 chunk_code 均属于本学科，违规率 0%。

## Q18. Obsidian 双向知识库同步如何做到“星图可见、本地可写、批注不丢”？

**结论：** 导出、星图、受控本地直写、反向回流四段闭环；用户手写区是唯一事实源，任何自动重建都只替换标记之外的内容。

- 星图拓扑：`GET /api/export/obsidian/graph` 把 MOC / 试卷归档 / 错题原子卡 / 知识点星图 / 个人画像组装为节点，边包含 Markdown `[[Wikilink]]` 引用边与 `kp_dependency` 先修依赖边，返回 `{nodes, edges, stats}`，Obsidian Graph View 可直接呈现“试卷 → 错题 → 考点 → 先修”的双链星图。
- 受控本地同步：`POST /api/export/obsidian/sync-local` 只接受 `[A-Za-z0-9_-中文]{1,64}` 的 `vaultDirName`，`../evil` 等路径穿越直接 400；文件写入 `${app.storage.root}/../obsidian-vaults/user-{userId}/{vaultDirName}`，并再次校验规范化路径必须落在用户 Vault 根内。
- 批注无损：每张笔记都带 `<!-- zhiyue:user-notes-start -->` / `<!-- zhiyue:user-notes-end -->` 保留区；再次同步时 `mergePreservingUserNotes` 只把新生成内容替换标记之外部分，标记内用户手写内容原样迁移，重复同步幂等（二次同步 `preservedUserNotes > 0` 且内容零丢失）。
- 反向回流：`POST /api/export/obsidian/import-notes` 从提交的 Markdown 提取保留区内容，upsert 到 `user_study_note`（16 张用户租户表之一）；`GET /api/notes?kpCode=&questionId=` 可查且严格 `user_id` 隔离；下次 preview / vault / sync-local 自动把数据库批注回填到对应笔记保留区。
- 测试证据：`ObsidianBidirectionalSyncTest` 3/3 通过——星图节点、Wikilink 边与先修边非空；首次同步 `created > 0`、手写批注二次同步保留、`../evil` 返回 400；反向导入后查询可见、跨用户不可见、重新 preview 自动回填、重复导入不重复落库。

## Q19. 五维个人认知画像、错因基因与跨学科能力矩阵是怎么算出来的？

**结论：** 全部由确定性公式与真实学习记录计算，LLM 只负责写导师评语，不参与打分。

- 五维雷达：概念精准度、运算稳定性、知识迁移力、前置基础牢固度、记忆保持力，分别由掌握度、错因占比、跨次快照增益、先修节点掌握均分、FSRS 稳定性与按期复习率计算，统一裁剪到 25–98 分。
- 错因基因：按 `question_analysis.error_type` 聚合出现次数与占比，形成可解释的错因 DNA。
- 高杠杆靶点：`leverage = (1 - mastery) × (1 + 0.35 × downstreamCount)`，其中 `downstreamCount` 是该知识点作为先修前提解锁的下游考点数；排序后取前 6 个，并生成 7 日提分攻坚处方。
- 跨学科矩阵：`subjectMatrix` 遍历用户全部有记录学科，返回 `subject/subjectName/taskCount/questionCount/wrongCount/avgMastery/dueReviewCount/topWeakKp`，支持数学、物理、408 等横向对比；`planCheckins`/`completedDays`/`streakDays` 由 `study_plan_checkin` 打卡表计算。
- AI 评语：`POST /internal/profile-insight`（HMAC）在真实 Key 下用 qwen-plus 生成 3 条带数据证据的评语 + 口号 + 复习节奏；无 Key 或异常时 `LearnerProfileService` 回退 `local_deterministic`，不影响原有字段。
- 测试证据：`SocraticHistoryAndProfileMatrixTest` 验证打卡 upsert、连续天数、矩阵字段与租户隔离；`ObsidianMergeAndProfileInsightTest` 验证 AI 不可用时回退 3 条确定性评语；AI 侧 `test_profile_insight.py` 5/5 通过。

## Q20. 持久化多轮苏格拉底导师如何做到“记得上下文、又不剧透”？

**结论：** 对话落库、历史回放、轮次感知、阶段化防剧透四件事分开做，AI 服务只负责生成当前阶段引导。

- 持久化：`socratic_message` 保存 user/assistant 消息、step、question_prompt、citations_json、spoiler_free、model；`POST /api/questions/{id}/socratic` 自动读取该题历史随 HMAC 请求发给 Python，并把本轮学生思考与 AI 回复写入数据库。
- 历史与重置：`GET /api/questions/{id}/socratic/history` 返回消息列表与 `roundCount`；`DELETE` 清空重置；两接口均先按 `user_id` 校验题目归属，跨用户返回 404。
- 轮次感知：AI 服务把 history 规范化为 OpenAI messages（最多最近 12 条）注入真实模型；离线确定性降级读取 assistant 条数计算 `roundCount`，在引导语中体现“连续对话 N 轮”。
- 防剧透：1 阶只定位前提与隐含条件，2 阶只给方法骨架与关键空位，3 阶才给完整溯源拆解；`spoilerFree` 在 1/2 阶为 true、3 阶为 false。
- 测试证据：`test_socratic_history.py` 3/3（离线轮次、MockTransport 消息序列、内部接口 history）；`SocraticHistoryAndProfileMatrixTest` 验证两轮持久化后历史 4 条、重置为 0、跨用户 404。

## Q21. AI 变式真批改与自适应微测验如何形成“练—评—补”飞轮？

**结论：** 真批改给出可执行反馈，错题自动进入 FSRS，组卷再优先命中高杠杆薄弱点，形成闭环。

- 真批改：`POST /api/variants/{id}/practice` 携带 `userAnswer` 时调用 `POST /internal/grade-variant`；真实 Key 下 qwen-plus 逐行核对关键概念、关系式、数值与结论，输出 `score/verdict/errorStep/feedback/improvementTip`；无 Key 或异常时 Python 关键概念项覆盖 + 数值重合度评分，后端还有 Java 本地确定性降级，三层都不可用也不会阻断练习。
- 连续掌握度：以 `score/100` 作为本次得分率，按 `0.25 × ratio + 0.75 × before` 更新 mastery 并写 `mastery_snapshot`；仍兼容旧 `result=correct|wrong` 自评模式。
- 自动复习：判定 `wrong` 或 `partial` 时，通过 `FsrsService.enqueue` 幂等把原题压入 `review_item`，响应返回 `autoEnqueuedReview`；重复提交不会重复入队。
- 自适应组卷：`POST /api/quiz/adaptive/generate` 按画像高杠杆靶点优先，从用户变式题与错题中交替组装 `count`（默认 5、上限 10）道题，返回 `quizId/focusKps/estimatedMinutes/items`，每题带 `leverageScore/leverageReason`。
- 契约：T026/T028/T029/T030 新增端点已全部补入 `docs/openapi.yaml`，当前 43 条路径 / 46 个操作 / 25 个 Schema，YAML 解析通过。
- 测试证据：`test_variant_grader.py` 4/4（全对、部分、错误、空答、MockTransport、HMAC）；`VariantGradingAndAdaptiveQuizTest` 5/5（AI 85 分连续更新、wrong 自动入队且幂等、AI 不可用本地降级、旧模式兼容、自适应组卷与租户隔离）。

## Q22. Anki .apkg 如何做到“真实可导入”？纸质复习卷如何避免中文乱码与二维码回链？

**结论：** 不生成伪 JSON，直接构造 Anki 2.1 标准 SQLite；PDF 用真实字体探测、逐字降级与 ZXing 真二维码。

- `.apkg` 本质是 ZIP：内含真实 `collection.anki2` 与 `media`（内容 `{}`）。SQLite 建 `col / notes / cards / revlog / graves` 五表，`col.ver=11`，`models/decks/dconf` 为合法 JSON；`notes.flds` 用 `\x1f` 分隔 Front/Back，标签规范为 `zhiyue::<subject>`、`kp::<kpCode>`、`type::wrong|variant|card`，按学科/章节分组 deck。
- 依赖 `org.xerial:sqlite-jdbc:3.46.0.0`（Apache-2.0），临时库写完立即读取字节打包，避免残留 WAL；测试用 SQLite JDBC 真实 `SELECT COUNT(*) FROM notes/cards`，不是字符串断言。
- PDF 使用 Apache PDFBox 3.0.2 + ZXing core 3.5.3：A4 黑白、答题留白线、卷首真实二维码。字体按 `simhei.ttf → msyh.ttc → simsun.ttc → Linux Noto/wqy → Helvetica` 顺序探测；SimHei 缺失 `² / ≤ / ×` 等字形时逐字降级为 `^2 / <= / x`，避免 `No glyph` 导致 500。
- 二维码：题目指向 `/task/{taskId}?q=`，变式指向 `?v=`，无 taskId 指向 `/review`；卷首 `qrTargetUrl` 与逐题 `qrUrl` 都来自真实任务/复习路由。
- 实测：`StudyExportControllerTest` 6/6；`final_acceptance.py` Wave 7 项 Anki **38 notes / 38 cards**、PDF **47,340 bytes**，跨用户导出为空。

## Q23. 多份试卷横向成长对比、已攻克 vs 顽固盲点与 90 天学习热力图如何计算？

**结论：** 全部基于落库事实与确定性公式；AI 只写教练建议，不参与数值判定。

- `GET /api/analytics/exam-comparison?subject=`：只聚合 `SUCCEEDED` 试卷，按 `created_at` 正序；每卷返回 `questionCount / wrongCount / accuracyRate(一位小数) / avgMastery(三位小数) / masteryDeltaFromPrev / errorTypeCounts / weakKps(Top3)`。`avgMastery` 优先取该卷 `mastery_snapshot` 的当时值，缺失才回退当前 mastery 或 0.5 中性先验。
- `conqueredKps`：历史曾错且（首末掌握度 `gain >= 0.08` 或最新 `>= 0.72`）；`recurringWeakKps`：错题出现次数 `>= 2` 且最新掌握度 `< 0.72`，按次数降序、掌握度升序。
- `summary`：`accuracyDelta`、`avgMasteryDelta`、`growthVelocity=(末卷-首卷)/(卷数-1)`、`bestExamTitle`、`focusRecommendation`。
- `GET /api/analytics/study-heatmap?days=90`：`days` 限制 7–365；聚合 `parse_task` 创建、`review_item.last_review`、`mastery_snapshot.created_at`、`study_plan_checkin.updated_at`、`socratic_message.created_at` 五类事件；`cells` 按天补齐，`level` 为 0 / 1–2 / 3–5 / 6–9 / ≥10，并计算 `activeDays / currentStreak / longestStreak`。
- 实测：`GrowthAnalyticsControllerTest` 7/7（排序、准确率、已攻克、顽固盲点、coach 两条路径、热力图长度与真实计数、跨用户隔离）；`final_acceptance.py` 返回 **5 份试卷**、热力图 **90 cells / 23 events / 3 active**。

## Q24. AI 跨卷考前冲刺教练如何生成？离线为什么不是模板废话？

**结论：** 有 Key 时由 qwen-plus 结构化生成；无 Key/异常时按真实统计字段确定性拼装，三端都有降级。

- `POST /internal/growth-report`（HMAC）接收 `subject / exams / conqueredKps / recurringWeakKps / summary`，返回 `headline / conqueredHighlights / persistentRisks / examDayChecklist / predictedGainRange / model`。
- 真实 LLM 使用 JSON 模式与容错解析；提示词要求引用试卷数、正确率变化、已攻克考点名与掌握度、盲点错误次数，而不是泛泛鼓励。
- 离线 `deterministic_rule` 会引用真实数据：如「3 份试卷正确率 0.0% → 50.0%，已攻克 2 个考点」「函数 40% → 78%（+38%）」「概率累计错 2 次」；并根据 `avgMasteryDelta` 给出提分区间与考前动作清单。
- Java 侧 `AiClient.growthReport` 调用内部接口，`GrowthAnalyticsService` 在 `exam-comparison` 响应注入 `coachReport`；AI 不可用时 Java 本地确定性策略无缝接管，不影响接口可用性。
- 测试证据：`test_growth_coach.py` 6/6（401、缺 exams 400、离线多情形、空历史、MockTransport、坏 JSON）；`GrowthAnalyticsControllerTest` 覆盖 AI 命中与降级两条路径；AI **230 项 / 86.49%**、后端 **148 项 / 83.01% 与 38.44%**、OpenAPI **59 路径 / 65 操作**。

## Q25. 手写笔记识别怎么做？为什么不是整页直接丢给视觉大模型？

**结论：** 整页单次识别在双栏手写卷上会串行、丢行、甚至吐坐标串，所以改成「按横向分段 + 失控检测 + 对半重切 + 备用模型兜底」。

- **分段识别**：`recognize_note(file_path, segments=2)` 把整页按横向切成 2 段、相邻 8% 重叠、长边缩放到 1600，逐段交给 `qwen3.5-ocr`，再按段序合并并去掉重叠行。
- **失控护栏**：单段输出满足任一条件即判为失控——`\quad` 出现 > 5 次、整行重复率 > 50%、出现非法 `\x` 转义、正文过短。命中后把该段对半重切再识别一次，仍失控则整页降级到 `qwen-vl-ocr`。
- **选项同质化告警**：选择题选项被识别成同一行/同一内容时返回 warning，提示人工校对，而不是静默当成正确结果。
- **实测依据**：块级 8 行印刷体 `qwen-vl-ocr` CER 0% / 0.62s；整页 `qwen-vl-ocr` 会输出坐标串而失效、`qwen3.5-ocr` 在双栏卷上 CER 19.2%；因此采用「分段 + 兜底」而不是单次整页。
- **入库前必须人工校对**：前端提供源码视图可直接改公式，改完再 `POST /api/notes` 落 `user_study_note`（`source=handwritten-note`）；知识库「我的笔记」抽屉用同一套 Markdown/KaTeX 渲染，与试卷错题卡共用检索与导出。
- 测试证据：`ai-service/tests/test_note_vision.py` 12 项覆盖分段、合并、失控重切、兜底与告警；前端批量队列最多 6 张。

## Q26. 知识库 / 知识星图为什么会出现「空白」？如何保证页面永远有反馈？

**结论：** 空白不是白屏，而是「数据为空或接口失败时模板整块不渲染」。三种情况分别补了空态、失败态与稀疏态，并且都不删除既有动效。

- **vault 为空**：右栏原本是 `v-if="activeFile"`，没有解析成功的试卷时整块不渲染。现补说明「双链笔记由解析成功的试卷自动生成」+「去上传试卷解析 / 导入手写笔记」两个入口。
- **接口失败**：`getObsidianGraph().catch(() => null)` 会把失败静默成 null，切到星图只渲染空画布。现在切到该 tab 会自动补拉一次，仍失败则展示「知识星图没能加载出来 + 原因 + 重新加载星图」。
- **节点稀疏**：只有 `00-MOC` 与 `04-个人画像` 两个节点时，力导向会把 13px 圆点撒在 480px 画布角落，看起来就是空白。节点 ≤ 4 时改用固定环形坐标、放大到 26px、标签常显并放大到 `zoom 1.6`，同时在头部提示「解析试卷后自动长出考点与错题节点」。
- **数字口径一致性**：`/api/mastery/overview` 的 `dueReviewCount` 与 `/api/review/today` 使用同一条件（`review_item.due_at <= NOW()`），实测全学科 11=11、`math_high` 7=7、`physics_high` 2=2，看板不再拿薄弱点数量冒充待复习数。
- **题框与页图对齐**：题目接口返回 `pageWidth/pageHeight`，前端按页图真实宽高分别归一化 bbox；A4 卷若统一按 1000 归一化会让题框整体下移约 40%。
- 验证证据：12 个路由页面巡检 0 网络异常 / 0 报错 / 0 横向溢出；页图接口 7/7 返回 200；报告薄弱点由后端补全为 `二次函数的图象与性质 38% / 权重 1.30` 这类可直接打印的行。
