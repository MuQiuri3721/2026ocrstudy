> 文档状态（2026-12-27）：本文为历史或专项证据记录，文中测试计数与知识包口径为当时结果；当前有效结论见 [DELIVERY_HANDOFF.md](DELIVERY_HANDOFF.md) 与 [SUBMISSION_REVIEW_20261227.md](SUBMISSION_REVIEW_20261227.md)。

# 项目与文档复查记录

检查日期：2026-12-21。代码基线：`3d9514a` 与检查开始时已有的未提交文档修改。

## 结论

项目可以运行，公网基本访问正常，但仍有影响校对、重新归因和微测验结果的业务缺陷，不能认定已经完成最终验收。

六份正式提交 PDF 已重写并生成；整套材料尚未定稿。AI 交互记录存在待补内容，旧 Word、实际 PPT 与新 PDF 的内容和统计没有全部同步。

本轮进行了只读源码和文档审计、现有自动化测试、本地隔离复现及公网只读浏览器检查。没有修复业务源码，没有改写公网试卷、笔记或复习评级，没有重新部署服务。保留了检查开始时已有的修改。

## 本轮实际验证

| 范围 | 结果与边界 |
|---|---|
| 前端 `npm test` | 11 个测试文件，47 项通过 |
| 前端 `npm run build` | TypeScript、Vite、PWA 构建成功；77 条预缓存 / 2674.78 KiB |
| 后端 `mvn test` | 153 项中 152 通过，1 项真实短信探针跳过，0 失败 / 0 错误 |
| AI 服务 `pytest -q` | 250 项通过，覆盖率 86.86% |
| 公网健康与真实登录 | `https://zhiyue.dreamlast.cn/api/health` 返回 200；demo 真实登录成功 |
| 公网页面巡检 | `/dashboard`、`/history`、`/upload`、`/review`、`/profile`、`/knowledge`、`/chat`；1440×1000 与 390×844 两档，共 14 组，页面级横向溢出均为 0，未捕获 pageerror 或 HTTP 4xx/5xx |
| 本地实时模式 | 隔离 H2 内存库与现有后端 JAR，完成登录与主要路由检查；没有启动 AI 服务，不将本轮算作真实识卷验收 |
| 人工校对 | 离线任务 101 经真实 UI 操作，确认收起原图会覆盖未保存题干和答案 |
| 学科切换 | 本地真实后端响应暂缓，仅改变响应时序，确认旧请求结果覆盖切换后的学科 |
| 离线笔记 | UI 导入图片、编辑标题和正文、保存后提示成功；刷新后“我的笔记 (0)”，无法找回 |

合计 449 项自动化测试通过、1 项跳过。通过现有测试不代表以下未覆盖业务场景正确。公网巡检只验证基本访问与布局，不包含真实短信、模型调用、Anki 客户端导入或系统打印。

## 业务缺陷

P1 表示优先修复，影响用户修改或学习结果；P2 表示随后修复的条件性或一致性问题。

### 1. P1：重新归因可能把上一轮结果当成本轮成功

- 位置：`ai-service/app/api/internal.py:130`；`backend/src/main/java/com/zhiyue/service/TaskService.java:252,285`；`backend/src/main/java/com/zhiyue/controller/InternalCallbackController.java:85`。
- 条件：Celery 模式，同一任务重新归因，worker 排队超过 10 秒，前端继续查询任务详情。
- 原因：新任务入队没有清除已有 Redis 终态；Java 对账读取结果时不校验执行轮次。上一轮 SUCCEEDED 被当成本轮结果落库，真正的新回调随后被视为 duplicate。
- 隔离复现：实际 `reconcileIfStale`，设置任务 `retryCount=1/status=RETRIEVING`，模拟 AI 返回旧 SUCCEEDED/result，得到 `SUCCEEDED retry=1`，旧结果被持久化一次。
- 建议：引入本轮执行标识贯穿入队、状态查询和回调；只接受当前轮结果，并在可靠入队时初始化本轮状态。

### 2. P1：人工校对收起或展开原图会丢草稿

- 位置：`frontend/src/components/QuestionReviewDrawer.vue:140`。
- 复现：打开任务 101 的人工校对，修改题干和答案，点击“收起原图”，两个字段立即恢复为保存前的旧值。本轮已做真实浏览器复现并截图。
- 原因：初始化表单的 watcher 同时监听 `showCrop`、页图 URL 和题目；切换显示状态时重复覆盖表单。页图异步到达也有相同风险。
- 建议：表单初始化与裁图渲染分开；只在打开新题目时初始化，保留当前编辑草稿。

### 3. P1：微测验把学生历史错答当参考答案

- 位置：`backend/src/main/java/com/zhiyue/controller/QuizController.java:107-119`。
- 事实：抽取 wrong/half 原卷题时，将学生的 `answerText` 填到 `referenceAnswer`，前端以“参考答案”展示。
- 影响：学习者再次看到自己的历史错误作答，可能误认为标准答案。
- 建议：使用经确认的标准解答；没有标准解答时明确标记缺失，并单独呈现历史作答。

### 4. P1：原卷微测的正确短答案固定被判错，掌握度回写说明失实

- 位置：`frontend/src/components/AdaptiveQuizDrawer.vue:63-94`。
- 复现：实际评分片段中，参考答案 `2`、提交 `2`，结果固定为 28 分 / wrong，因为所有小于 4 字符的答案都走固定低分分支。
- 原因：原卷题分支使用浏览器字符串匹配评分，没有调用 AI；该分支展示的 `masteryAfter` 也是本地计算，没有相应掌握度持久化请求。变式题分支另有真实后端调用，不能混为一谈。
- 建议：统一使用可靠的服务端判题与掌握度更新；在完成前明确展示人工核对或启发式判定，不称 AI 逐行批改与实时回写。

### 5. P2：重新归因保留过期知识点、分析与变式

- 位置：`backend/src/main/java/com/zhiyue/service/CallbackPersistenceService.java:174,202,235`。
- 隔离复现：真实持久化服务与内存 H2，先写入 Q1=KP_A/wrong 及旧分析、旧变式；第二轮改为 KP_B/correct 且分析、变式为空。结果仍有 KP_A+KP_B、旧分析 1 条和旧变式 1 条。
- 复习队列也仍保留原错题；这一点需要同时明确“人工改正后是否继续复习”的产品规则。旧知识点、分析和变式残留已能独立确认。
- 建议：按当前轮权威结果替换派生数据，显式处理空集合与删除；同步定义复习队列的更新规则。

### 6. P2：加载期间切学科，旧数据覆盖当前视角

- 位置：`frontend/src/views/history/HistoryView.vue:74`、`frontend/src/views/review/ReviewView.vue:113`、`frontend/src/views/dashboard/DashboardView.vue:838`。
- 真实 UI 复现：暂缓全学科 `/api/tasks?page=1&size=50` 响应，切换高中化学后再放行；只发生全学科请求，页面当前标题为高中化学，归档统计仍为 4 卷 / 12 题 / 7 错题。取到的任务仍包括数学、物理和 408。
- 原因：单个 in-flight Promise 被不同学科的加载调用复用，并且没有校验响应对应的学科。
- 建议：按学科管理请求或使用序号丢弃过期结果；切换后保证为新学科发出请求。看板预测也应一起处理。

### 7. P2：离线笔记保存提示成功，实际丢失

- 位置：`frontend/src/api/client.ts:284`、`frontend/src/components/NoteImportDrawer.vue:135-160`。
- 真实 UI 复现：离线模式导入样图，将标题设为“QA离线笔记持久化”，人工编辑正文后保存；提示“已存入知识库”，草稿移除，刷新后“我的笔记 (0)”。
- 原因：演示 `saveNote` 只返回 ID，不保存到任何存储。
- 建议：离线模式实际存入本地知识库，或明确禁用保存并保留可导出的编辑内容。

### 8. P2：用户名与另一个账号手机号重合会导致登录 500

- 位置：`backend/src/main/java/com/zhiyue/dto/RegisterRequest.java:14`、`backend/src/main/java/com/zhiyue/service/AuthService.java:147`。
- 隔离复现：A 的手机号与 B 的用户名相同，实际 MyBatis 登录查询 `username=account OR phone=account` 返回两条，`selectOne` 抛 `TooManyResultsException`，全局处理为 500。
- 建议：明确用户名与手机号的命名空间和查找优先级，注册时防止跨字段冲突，并处理既有冲突账号。

### 9. P2，条件性：前端超时早于后端 AI 超时

- 位置：`frontend/src/api/client.ts:87`、`backend/src/main/java/com/zhiyue/service/AiClient.java:37`。
- 前端默认 15 秒，部分对话/苏格拉底/变式批改请求未单独覆盖；后端允许等待约 20 秒。15～20 秒才完成的正常响应可能被浏览器提前判失败，对话还可能已在服务端落库。
- 这是代码层确认的时间预算不一致，本轮没有调用外部模型复现慢响应，也不据此认定当前所有 AI 请求都失败。
- 建议：统一超时预算、取消和幂等重试规则，必要时改为异步任务。

## 文档完成状态

| 正式材料 | PDF 页数 | 当前状态 |
|---|---:|---|
| `submission/01-project-plan.pdf` | 12 | 已重写生成，仍需统一旧入口与口径 |
| `submission/02-design-innovation.pdf` | 6 | 已重写生成，Anki/FSRS 文案需收敛到已验证能力 |
| `submission/03-technical-research.pdf` | 10 | 已重写生成，需与统一统计和实测边界同步 |
| `submission/04-development-doc.pdf` | 15 | 已重写生成，复习通知等规划内容需明确标识 |
| `submission/05-test-doc.pdf` | 9 | 已重写生成；现有用例未覆盖本轮发现的问题 |
| `submission/06-ai-interaction-record.pdf` | 7 | 未完成，仍有待整理过程记录 |

六份 PDF 均可解析，文字层未发现替换字符或 `??` 引用。此次没有逐页重新进行全部视觉排版验收。

### 必须收尾的文档问题

1. **AI 交互证据未完成。** `submission/06-ai-interaction-record.tex:62,129-143` 明确记录仅为工程摘要，六份 trace 与截图待整理；`:14` 未写清具体模型版本。应补入可核对的实际提示词、回复、修改和复查记录。官方模板对原始会话附件使用“可将”，不能把 JSONL 导出误称为唯一强制格式；当前内容缺项本身需要补齐。

2. **实际 Word/PPT 仍旧。** `planning/知阅启思-答辩PPT.pptx` 第 12 页仍是 AI 124 / 后端 95 / 前端 16；相邻 Markdown 却是 124 / 148 / 32；当前实测为 250 / 152 / 47。`planning/知阅启思-项目制作计划书.docx` 第 56 段仍是三个学段、四类卡片、6,462 边，相邻 Markdown 已不同。外层同名文件与 planning 副本哈希一致，不能靠只同步副本解决 Office 与 Markdown 的差异。

3. **入口与统计不统一。** `README.md:21` 仍主要指向旧 planning；`:5` 写 6,531 边，`:257` 又写 6,462。当前注册表合计为 30 学科 / 4,556 知识点 / 40,448 卡 / 6,531 边。`frontend/src/components/EvalAuditDrawer.vue:23` 仍显示 390 项测试。旧 `docs/plan/project-plan.tex` 还保留不同耗时和精档主路径口径，应明确归档，正式材料入口应唯一。

4. **验收状态互相矛盾。** AI 交互记录 `:190` 仍说专用账号公网写入待补，但 `05-test-doc.tex:20,275` 与功能验证报告已写完成。`QA_THREE_ROUNDS_20261221.md` 顶部补记已部署，末尾仍保留“线上尚未应用”的历史条目，应加清晰的已解决标识或历史说明。

5. **部分能力文案超过当前实现或证据。** 开发文档 `:418` 写“通知（复习提醒，可关闭）”，本轮未找到对应通知权限、推送或提醒实现。创新报告 `:142` 的手机 Anki/FSRS 表述需澄清；实际导出新卡，没有迁移本站 FSRS 学习进度的证据，也尚无 Anki 客户端导入实测。不能据此断言 apkg 格式坏了。

6. **提交版本未固定。** 本轮开始时六份 tex/PDF、README、交接文档已有未提交修改，两份 12/21 新报告和 figures 仍未跟踪。正式提交前应固定版本和材料清单，防止上传旧稿。本轮未自行提交或推送。

## 建议处理顺序

1. 修复重新归因轮次、校对草稿、参考答案和微测判题；增加能击中这些场景的回归。
2. 处理重新归因数据替换、学科请求竞态、离线保存和登录冲突，再验证慢 AI 请求。
3. 以六份 submission 材料为正式入口，统一统计、Word/PPT、验收状态，补齐真实 AI 交互记录。
4. 固定版本后重测真实识卷、人工校对重算及导出；补充真实手机输入、Anki 导入、独立试用等尚缺的验收证据。

## 证据与本地环境

- 浏览器证据：`.cache/audit-20261221/browser-evidence.json`、`public-smoke.json`、`draft-before.png`、`draft-after.png`、`note-after-save.png`、`public-mobile-dashboard.png`。
- 后端隔离复现源码：`.cache/audit-20261221/ZhiyueAuditRepro.java`，使用实际项目类、现有测试依赖和内存 H2；不修改生产账号。
- 本轮启动本地 Vite 5173 和隔离 H2 后端 8080，未启动 AI 服务，也未关闭或重启已有服务。检查结束时保留这两个新进程，按用户规则不擅自停止；内存测试数据仅属于本次隔离实例。
- 本地隔离实例没有生成种子原卷图片，任务 1 的 raw/processed 图片返回 404；此现象不作为公网新发生的缺图故障。
