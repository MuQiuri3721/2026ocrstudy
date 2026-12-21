# 知阅启思 · AI 侧增量工作记录

> 历史证据声明（2026-12-21）：保留正文原执行日期、环境、样本与结果；本文不是当前版本的验收结论或提交主稿。当前材料见 [提交指南](SUBMISSION_GUIDE.md)，修复与最新回归见 [本轮复查记录](PROJECT_FIX_VERIFICATION_20261222.md)。


> 只记录「在既有代码基础上我做了什么」，不重复原作者的架构设计与功能定义。
> 全部条目都有对应提交或可复现脚本；前端视觉细节不在本文范围（交由另一个 AI 处理）。

## 0. 起点与边界

接手时仓库已有完整骨架：Java 后端（8 态任务状态机、JWT、MyBatis-Plus）、Python AI 微服务（OpenCV + PaddleOCR + FAISS + LangChain/LangGraph + 大模型）、Vue 前端（10 个页面）、Docker Compose。历史 47 次提交中 24 次为原作者。

我的提交：`e9eb09b`（12-12 01:18）与 `95f18e8`→`a7dc4cf` 等，共 23 次，全部为可验证的功能、修复、数据或文档。

---

## 1. 让它真正能跑起来

| 问题 | 处理 |
|---|---|
| 本机 JDK17 / Python3.12 / Node 路径不统一 | 定位并固化启动方式，`run_ai.py` 一条命令起 AI 服务 |
| Windows 控制台 GBK 导致中文乱码 | `chcp 65001` + 启动脚本写 UTF-8 **带 BOM**（无 BOM 时 PS 5.1 按 ANSI 读中文注释，报「数组索引表达式丢失」） |
| Tomcat 起不来：`%TEMP%` 不可写 | 统一 `-Djava.io.tmpdir` 到仓库内可写目录 |
| Vite 只监听 `::1` | 记录为 `http://localhost:5173`（127.0.0.1 连不上） |
| 前后端回调密钥不一致，内部调用全 401 | `run_ai.py` 加载 `.env` 并强制覆盖 `INTERNAL_SIGN_SECRET` |
| 外呼被系统代理变量打穿（`NO_PROXY` 含 `[::1]`） | 所有 `httpx.Client` 加 `trust_env=False` |

## 2. 移动端可用（拍照即用）

- `UploadView.vue`：新增 `capture="environment"` 的相机输入（手机直接调后置摄像头），与相册/PDF 分开。
- `AppLayout.vue`：390px 断点改为底部 tabbar（看板/上传/归因/复习/更多）+「更多」抽屉。
- 横向对比矩阵在窄屏被挤成一列：加 `min-width` + `nowrap`，改成**卡内横向滚动**，不撑破页面。

## 3. 知识包：24 → 30

新增 6 个学科包，全部走同一流水线（`taxonomy.json → 卡片生成 → FAISS 索引 → SQL 种子`）：

| 学科 | 知识点 | 卡片 |
|---|---|---|
| 数字电子技术 | 45 | 283 |
| 模拟电子技术 | 45 | 283 |
| 大学物理 | 45 | 283 |
| 程序设计（C 语言） | 38 | 230 |
| 高等数学 | 33 | 225 |
| 线性代数 | 24 | 168 |

- 生成器落在 `ai-service/scripts/`：`generate_engineering_taxonomy.py`、`generate_engineering_cards.py`、`generate_college_math_taxonomy.py`、`generate_linear_algebra_taxonomy.py`、`add_engineering_pack.py`，素材包在 `scripts/packs/{analog,physics,programming}.py`。
- 索引每包独立，`build_index.py --multi-subject` 统一构建，检索 p95 < 50 ms。
- 同步更新 `registry.json`、`seed_knowledge_full.sql`、`subject_config`，重启后 30 个学科可见。

## 4. 短信注册：从「日志模拟」到「手机真收」

- `AliyunSmsSender` 同时支持 `dysms`（短信服务）与 `dypns`（短信认证服务，个人免资质）。
- 配套：`SmsSender` 接口、`LogSmsSender`、`WebhookSmsSender`、`CaptchaService`（图形码）、`AliyunRpcSigner`（RPC 签名）。
- 测试与文档：`SmsAuthFlowTest`、`SmsProbeTest`、`AliyunRpcSignerTest`、`docs/SMS_SETUP.md`。
- 踩平的三个坑：
  1. **接口域名**：dypns 必须打 `https://dypnsapi.aliyuncs.com/`，用 dysms 域名报 `Specified api is not found`。
  2. **编码**：`.env` 以 properties 读取时按 ISO-8859-1 解码，中文签名要写 `\u6052\u521b\u8054\u4f17`，否则报「签名或者模版无效」。
  3. **模板变量**：模板含 `${min}`，调用必须带 `min` 参数。
- 结果：手机真实收到验证码，`/api/auth/code/sms` 返回 `code=0`，注册成功（userId=2）。

## 5. 视觉/解析：真卷从 0 题到可用

| 改动 | 效果 |
|---|---|
| 红笔标记按「列归属 + 题带匹配」 | 合成卷标记准确率 84% → **97.73%** |
| 作答行切分：缩进阈值改用题干高度 | 作答识别率 31.6% → **67.6%** |
| 栏检测改为竖向空白投影（gutter） | 页边手写不再误判双栏 |
| **按题号序列切题**（严格递增、跳号≤6、贴左栏） | 真卷 0→6、1→3/5/4/7 |
| **左侧 16% 窄条 2× 放大 OCR 补小字号题号** | real_0 6→**9**（Q1–Q9 连续）、R05 7→**8** |

- 触发策略：只有题号序列**出现断号**时才跑窄条 OCR，合成卷不受影响（P50 保持 1.06 s）。
- 双栏：走产品 API 实测 `P02`/`P10` 均 6/6 题；先前判为「双栏失败」是跳过预处理的假阴性（预处理前两栏 x 投影粘连）。
- 修复的真 bug：
  - `ValueError: ... is not in list`（旧逻辑对切簇后重新 `.index()`）
  - 「二、填空题」被解析成第 2 题，整页吞成一题
  - `TextLine` 是 frozen dataclass，原地赋值抛 `FrozenInstanceError`

## 6. 双档解析：快档 / 精档（MinerU 支路）

项目对外承诺两条硬指标：**单页 P95 ≤ 30 秒**、**8 GB 单机、主线零 PyTorch**。而版面与公式精读必须用视觉模型。所以这里不做「替换」，做「双档」——快档保承诺，精档给公式密集卷一条可选支路。

| 档位 | 链路 | 单页耗时 | 适用场景 |
|---|---|---|---|
| 快档 | OpenCV 预处理 + 本地 OCR + 启发式切题 | 合成卷 1.06 s，真卷数秒 | 日常刷题、课堂随拍 |
| 精档 | MinerU（版面 + 公式 + 阅读顺序）→ 结构化 → VLM 复核 | 60–180 s | 讲义、公式密集卷、需要 LaTeX 的题 |

实现要点：

- `ai-service/app/pipelines/mineru_adapter.py`：子进程调 MinerU，读回 `*_middle.json` 转成统一 blocks，带 `available()` 探测与 600 s 超时。
- `orchestrator`：`parseMode=precise` 且 MinerU 可用才走精档，**任何异常自动回退快档**；非法 `parseMode` 一律回落 `fast`。
- 多页一次性进同一子进程（模型加载约 60 s，逐页调用会每页重付一次加载成本）。
- 依赖隔离：MinerU 装在独立 venv（`mineru2-venv`），不进主线 `requirements`，镜像仍是轻量 ONNX 栈。
- 前端：上传页「解析档位」下拉（快档 · 本地 OCR / 精档 · 视觉模型逐题精读），选择落库到 `pipelineVersion`。
- 文档：`docs/PRECISE_PARSE_MINERU.md`；单测 `tests/test_mineru_adapter.py`。

实测（同一张公式密集卷）：

| 模式 | 单页耗时 | 题数 | 平均置信 | LaTeX 条数 |
|---|---|---|---|---|
| 快档 | 约 1–3 s | 10 | 33.9 | 0 |
| 精档（MinerU 直跑） | 99.6 s | 5 | 64.6 | 有 |
| 精档（hybrid：MinerU + VLM 复核） | 84.4 s（单页）/ 176.2 s（两页） | 4 / 9 | 45.8 / 79.8 | 6 |

这组数字是「双档」存在的理由：**精档不是为了更快，而是为了在公式场景把置信度和 LaTeX 覆盖率拉起来**；快档保证 90% 的日常场景不超时。

## 7. 学情与报告：把「做了但没接」的接上

- **可校准预测**（`PredictionService` / `PredictionMath` / `KpPrediction`）：90% 置信区间、ECE 校准、逐知识点「证据充分度」。
- **反事实沙盘**（`/api/mastery/what-if/{code}`）：`若把某个先修补到 80%，当前知识点能涨多少`，实测「虚拟内存 41% → 61.1%，+20.1%」。
- **90 天热力图**（`StudyHeatmapCard.vue`）：13 周 × 7 天，五级色阶。
- **多卷成长对比**（`ExamComparisonCard.vue`）：正确率/掌握度/错误结构横向比对 + 考前冲刺清单。
- **结论回原卷**：归因卡片可跳回原卷对应题框高亮（`/task/{id}?q={questionId}`）。
- **报告可读化**：新增 `JsonText`，把 `{"claim_id":"c1",...}` 渲染成 `c1 → CHK-0031、CHK-0032`，实测原始 JSON 片段 8 处 → **0 处**。

## 8. 提示词分层（Triage）

`ai-service/app/llm/triage.py`：先判断这道题要答到多深，再决定用哪套提示词与预算。

- 五档 `T0–T4`（`TierSpec`），判定顺序：开放题 > 证明/多问 > 事实 > 概念 > 应用 > 默认。
- 输出直接进 `chat` 的响应体（`tier` 字段），前端展示「本次按 T2 深度作答」。
- 效果：同一问题按档位给 138 / 280 / 530 字等不同深度，避免「一句话问题回一篇论文」。
- 单测：`tests/test_triage.py`。

## 9. 参赛材料：LaTeX 项目计划书

- `docs/plan/project-plan.tex`（21 KB）→ `project-plan.pdf`（10 页，214 KB），并复制一份中文名 `知阅启思-项目计划书.pdf`。
- 结构对齐大赛模板：项目概述（背景/意义/创新点）→ 方案设计（总体架构/功能设计/关键技术）→ 项目计划（技术/资源/市场可行性 + 进度）→ 总结与展望。
- 内含 TikZ 绘制的五层架构图、4 张数据表、目录；`xelatex` 两遍编译通过。
- 内容口径与代码一致：30 学科 / 4500+ 知识点 / 双档解析 / 可校准预测 / 短信双因子。

## 10. 安全与工程

- 关闭 Spring 默认安全用户（启动日志不再打印 `Using generated security password`）。
- CORS 改为可配置 `app.cors.allowed-origins`（默认 localhost + 192.168.* + 10.*），内网手机可访问。
- 客户端断开不再刷 100+ 行 ERROR 堆栈（处理 `AsyncRequestNotUsableException`）。
- 上传文件名 300 字符导致 500：新增 `safeName()` 截断。
- 测试环境隔离短信通道（`provider: log`），`mvn test` 不再打真实网关。
- **二级索引补齐**：租户拦截器给 16 张业务表自动追加 `user_id = ?`，而两套 schema 原本 0 条 `CREATE INDEX`，等于每次查询全表扫描。已补 14 个复合索引（`parse_task(user_id,id)`、`question(user_id,task_id)`…），`SchemaIndexTest` 同时断言索引存在且 `EXPLAIN` 命中。
- **AI 故障脱敏**：`AiClient` 原来把 `Connection refused: http://127.0.0.1:8000/internal/tasks` 直接回给前端；改为记日志 + 统一 `解析服务暂时不可用，请稍后重试`。
- 401 不再暴露 axios 原文，改为内联中文原因；令牌失效统一回登录页。

## 11. 基准与数据资产

四套基准，全部可复现：

| 基准 | 数据 | 指标 |
|---|---|---|
| 合成卷 | 10 页内置样卷 | 题号 F1 **1.0**、红笔 **97.73%**、字符召回 **99.19%**、P50 **1.06 s** |
| 拍摄退化 | 同 10 页 × 4 变体（旋转/透视/阴影/模糊）共 36 张 | 题号 F1 91.16%、红笔 85.82%、字符 92.08% |
| 真实手写（公式） | CROHME 1199 张真实笔迹 | 字符召回 **49.6%**（暴露短板） |
| 真实手写（中文） | CASIA-HWDB2-line 30 行 | 字符召回 **92.9%**、整行全对 6.7% |
| 真卷 | 6 页真实试卷 | 合计 **31 题**，最难的满页手写页 **0 → 9 题** |

产物：

- 指标：`data/benchmark/{results,capture,real_hand,answered,handwriting_text}.json`
- 样本：`data/samples/papers/{answered,real_hand,real_hand_text,real_exams}/`
- 文档：`docs/BENCHMARK_BASELINE.md`、`BENCHMARK_CAPTURE.md`、`BENCHMARK_COLLECTION_GUIDE.md`（真卷采集规范：40 清晰/20 模糊/15 倾斜/10 强光/10 黑白/30 红笔）、`docs/review.html`（人工核对页）

## 12. 工具链（23 个脚本）

| 类别 | 脚本 |
|---|---|
| 基准评测 | `benchmark_vision.py`、`evaluate_real_pages.py`、`benchmark_handwriting_text.py` |
| 样本生成 | `make_answered_samples.py`、`make_capture_samples.py`、`make_capture_report.py`、`make_real_hand_samples.py`、`make_handwritten_sample.py` |
| 端到端/探针 | `e2e_live.py`（11 步全链路）、`probe_edges.py`（越权/空文件/非法学科/分页）、`probe_concurrency.py`、`dypns_probe.py`、`audit_knowledge.py` |
| 调试 | `probe_lines.py`、`probe_parse.py`、`probe_structure_debug.py`、`experiment_layout.py`、`debug_cluster.py` |
| 运维/补丁 | `patch_orchestrator.py`、`patch_trust_env.py`、`mobile-harness.html`、`review_labels.py`、`endpoint_diff.txt` |

测试现状：后端 120（1 skip）、AI **164**、前端 32。

## 13. 还没做的 / 交接

- **前端视觉统一**（本文不覆盖，交另一个 AI）。
- 双栏真卷只有 2 张，样本仍少。
- `R03` 第 6 题、`R04` 的 Q10（作文标题误判）。
- 真实手写公式识别仍弱（CROHME 49.6%），中文手写行 92.9%——这是产品最真实的短板。
- 已知体验缺陷：AI 离线时建任务直接 503 且错误里带内网地址（`http://127.0.0.1:8000/internal/tasks`），应改为可重试的排队态。

## 14. 前端交付（视觉与交互）

> 这一节记录 2026-12-13 那轮前端重做。代码已并入本仓库（合并提交 `922323d`），不是另一份副本。
> 定位：**看板是深色「夜色」页，其余页面保持浅色「纸墨」**；两套皮肤共用同一份排版语言。

### 14.1 设计系统（先行，不是事后调色）

| 文件 | 作用 |
|---|---|
| `frontend/src/styles/tokens.css` | 纸墨 token：纸底 `#F7F7F4`、墨 `#17181A`、朱红 `#B42318`、玉 `#067647`、琥珀 `#B54708`、发丝线 `#E7E6E1`、圆角 3/6/10/14/18、`--paper-grain` 纸纤维 |
| `frontend/src/styles/main.css` | 全局排版：`.page-container`（max 1280 / padding 30 34 56）、`.page-header`、`.section-label`、`.editorial-table`、Element Plus 覆写；补齐了原项目缺失的 `.box-head/.box-title/.box-sub/.table-card/.table-scroll` |
| `frontend/src/styles/motion.css` | 动效层：`ink-drift / seal-stamp / line-rise / fade-rise / sheen-sweep`、`[data-spotlight]` 聚光、`.magnetic/.tilt/.hover-lift`、路由 `.page-enter/leave`；`prefers-reduced-motion` 全量降级 |
| `frontend/src/composables/useMotion.ts` | `useCountUp / useMagnetic / useTilt / useCardSpotlight / useScramble` |
| `frontend/src/utils/chart.ts` | ECharts 主题收口：`paperTheme` + `nightTheme`、`initChart()`（幂等）、`autoResize()`（ResizeObserver + rAF 合并）、`tooltipDot()`、`CHART_INK / NIGHT_INK` |

### 14.2 壳层：顶栏取代左侧栏

- `layouts/AppLayout.vue`：左侧栏整条删除，改为**一行顶栏**（品牌印章 / 搜索 Ctrl K / 学科选择 / 评测审计 / 离线·实时 / 用户 / 菜单）；
  `.topbar` 高度 56，`.topbar--dark` 只在 `/dashboard` 生效（`isNight`）；`.main-canvas--night` 同步切换底色 `#100F12`。
- `components/design/FolderNav.vue`：浮动的**文件夹式菜单**（132×88，可拖拽、`localStorage` 记位置、右键收起为边缘小标签、悬停展开药丸导航）。
- `components/vue-bits/`：`CursorGrid`（登录页光标网格）、`GradualBlur`（底部渐隐）、`StarBorder`（描边流光按钮）。

### 14.3 看板（深色页）

- `views/dashboard/DashboardView.vue` + 4 个新组件：
  - `Galaxy.vue`：星空背景（移植 ReactBits Galaxy 到 Vue，零依赖，`transparent` 模式叠在页面上）。
  - `BendCarousel.vue`：**整页转盘**五屏 —— 今日摘要 / 错题成因 / 注意力分布 / 待攻克知识点（表格）/ 成长档案（内嵌 `GrowthAnalyticsSection`）；拖拽、滚轮、←→ 翻页，点边缘片直接定位。
  - `ScrollVelocity.vue`：倾斜滚动的章节读数带。
  - 手写的「灌墨数字」：超大数字化作
柱状图（`--fill` + `clip-path` 两层文字），配 0/60 达标/100 标尺与指针；右侧朱红印章式「本轮诊断」卡配紫色硬阴影（撞色 `#E8433B / #7C5CFF / #E8D44D / #4FC3A1`）。
  - 动作三行做成**错落阶梯**（`padding-left: 0 / 38 / 84px`，不是对齐网格）。
- `utils/chart.ts` 提供 `nightTheme`，看板内所有 ECharts 自动走夜色配色。

### 14.4 登录页

- 左侧学术首屏（朱文印章 + 宋体大标题 + line-mask 逐行揭示 + 三条证据），右侧表单卡：`CursorGrid` 光标网格 + 卡片 3D 倾斜 + 磁吸按钮 + `sheen` 流光。

### 14.5 图表统一（全站）

- 五处图表（看板柱图/折线、成长对比、画像雷达、知识图谱）全部改为 `initChart()` + 主题，删掉各图自写的 Hex 与 `window.resize`；尺寸变化改由 `autoResize` 的 ResizeObserver 驱动（侧栏收起、分屏都能重排）。
- 数据点 ≤3 时自动显示符号，图例只留「综合掌握度 + 最弱考点」，其余降为灰阶虚线/点线。

### 14.6 验证与遗留

- `npx vue-tsc --noEmit` **EXIT=0**；`/dashboard`、`/knowledge`、`/login` 均在真实浏览器核对过；合并后在 `http://localhost:5173` 实测顶栏 / 文件夹 / 星空 / 转盘 / 读数带全部就位。
- 合并时保留了功能侧的增量：短信注册 UI（`LoginView` 取功能版）、`vite.config` 的 watch 忽略规则、预测卡 `.prediction-card`（模板保留，样式从旧版按选择器移植）、移动端 `mobile-tabbar` + 「更多」抽屉。
- **遗留**：① 其余四页（上传 / 复习 / 知识库 / 画像）仍是旧版浅色，统一方案见下条；② 成长档案那一屏内部的卡片仍是浅色，在深色片里偏亮；③ `DataWheel.vue`（小转盘）已被 `ScrollVelocity` 取代，文件可删。

### 14.7 其余四页的统一计划（未开工）

1. 抽三个公共件：`PageHeader`（标题 + 一行元信息 + 右侧动作）、`SectionLabel`（细线 + 小标题 + 右注）、`Figure`（图 + 图注）。
2. 三条硬规则：每页**只有一个** 72–120px 视觉锚；全页最多**一张**卡（其余用通栏细线 + 留白）；朱红只承载「问题 / 待办」，不做装饰。
3. 深色专属元素（星空、撞色、转盘）不搬到浅色页；浅色页用纸质印刷语言：发丝线、图注、边注、编号。
4. 顺序：上传页 → 复习页 → 知识库 → 画像（上传页最能体现「进度 / 解析」的叙事）。

## 14. 后端数据口径与可靠性（P0/P1）

| 问题 | 修复 |
|---|---|
| 掌握度只在「变式题批改」被更新，试卷解析写回调不写——做卷子看板不动 | `CallbackPersistenceService.persistMasteryUpdates`：按 `markType`（wrong 0.2 / half 0.45 / correct 0.9，none 跳过）写 `mastery` 与 `mastery_snapshot`，沿用 Beta 平滑 + 指数滑动 |
| `fullScore` 恒为 6，真卷 15 分题按 6 分算 | Python 侧从题干抽「本小题 15 分」，抽不到按 6 分兜底；得分按比例写回 |
| 正确率把「未批改（none）」算成正确，而得分算 0 | 正确率/得分只统计有批改的题（graded），none 单列「未批改」 |
| 五维画像是硬编码常量 | 公式与口径写入 `docs/PROFILE_METHODOLOGY.md`（含默认值与局限性） |
| 删除任务不级联，旧题仍参与统计 | `TaskService.delete` 级联清理 question / analysis / kp / variant / review / snapshot，并清掉试卷摘要 |
| 重跑归因后旧 qid 残留 | 回调解按 qid 对账，未出现的子表与题目一并删除 |
| 幂等键缺失，SELECT 后 INSERT 有竞态 | `question(task_id,qid)`、`question_analysis(question_id)`、`question_kp(user_id,question_id,kp_code)` 唯一索引（H2+MySQL），插入撞键走更新分支 |
| 失败任务直接判死 | `TaskGuard` 自动重试 3 次（间隔 2 分钟），超限写 `task_dead_letter`，H2/MySQL 通用参数化时间 |
| 没有观测手段 | 慢 SQL 日志（>300ms WARN）+ Actuator metrics（hikaricp.* 等） |
| 多卷对比每次 8.4 s | JVM 内缓存按用户维度，指纹未变直接命中，实测 11 ms |

## 15. P2 决策与结果

| 项 | 处理 | 理由 |
|---|---|---|
| 多卷对比 AI 评语异步 | ✅ 已做（`8e65671`） | 首次请求 329 ms 返回确定性评语（`coachPending=true`），后台补齐 AI 评语后缓存替换；12 秒后 34 ms、`model=qwen-plus`。命中 pending 缓存会自动重排刷新 |
| MinerU 常驻 worker | ⏸ 不做 | 只有精档会用到，且精档是可选支路；常驻会长期占用 ~1 GB 内存，与「8 GB 单机」承诺冲突 |
| Obsidian 预览缓存 | ⏸ 不做 | 176 ms，用户不常点，收益低于维护成本 |
| 多实例缓存一致性 | 📌 已记录风险 | 多卷对比缓存是 JVM 内实现，多实例需换 Redis |

当前状态：后端 122 测试通过（1 skip），前端 32，AI 164；`tools/e2e_live.py` 11/11 通过；三端端口 8080 / 8000 / 5173。

## 16. 全站巡检与数据链路修复（2026-12-15，Wave 9）

| 问题 | 根因 | 修复 |
|---|---|---|
| 知识库看不到手写笔记 | vault 为空时右栏整块 `v-if="activeFile"` 不渲染，`user_study_note` 无处可看 | 新增 `POST /api/notes/ocr`、`POST /api/notes` 与「我的笔记」抽屉；vault 空 / 图谱失败 / 节点稀疏三种情况各补空态与重试入口 |
| 知识星图看起来是空白 | 节点只有 MOC + 画像两个，力导向把 13px 圆点撒在 480px 画布角落 | 节点 ≤ 4 时改固定环形坐标 + 26px 节点 + 标签常显 + `zoom 1.6`；头部补节点数与稀疏提示 |
| 图谱接口偶发失败后星图永久空白 | `getObsidianGraph().catch(() => null)` 静默吞错，切 tab 只渲染空画布 | 切到星图 tab 自动补拉一次，仍失败则展示可重试失败态 |
| 任务详情页图停在「该页扫描图暂不可用」 | `hydrateServerPageImages` 写的是入参原始对象，不是 `task.value` 的响应式代理 | 改写 `task.value.pages`，blob 到位即触发重渲染 |
| 前端不消费后端页图 | 适配器对 `demo/` 路径强制回退内置矢量卷 | 统一回源后端页图，仅在 blob 未就绪时留空，避免题框画到另一张卷子上 |
| A4 卷题框整体下移约 40% | bbox 是页图像素坐标，前端一律按 1000 归一化 | `/api/tasks/{id}/questions` 返回 `pageWidth/pageHeight`，前端 x/y 分别按页宽页高换算 |
| 4 个种子任务页图 404 | DB 引用的 `demo/paper-*.png` 从未落盘 | `tools/gen_demo_pages.py` 生成 4 张与题干逐字对应的页图（raw + processed），并把题目 bbox 重排到 200/360/520 |
| 报告薄弱知识点两行都是「核心知识点（KP）」 | `analysis_result.weak_points` 只存 kpCode 数组，前端当对象数组读 | 后端解析并补全名称/章节/掌握度/考纲权重/错题数，按 `priorityScore` 降序返回 |
| 报告空表格与空章节 | 16 题全未批改时 `weakPoints` 为空、`wrongQuestions` 为空 | 两处补说明文案（「本卷暂无薄弱知识点…」「没有判定为错误的题目…」） |
| 看板待复习 5 ≠ 复习页 11 | `/mastery/overview` 没有 `dueReviewCount`，前端拿 `weakTop.length` 兜底 | 后端补真实计数（`due_at <= NOW()`，与 `/api/review/today` 同口径），分学科同样一致 |
| 历史搜「物理」搜不到 | 检索只覆盖 `fileName` 与 `taskNo` | 检索范围纳入学科名，placeholder 同步为「搜索试卷名、任务号或学科」 |
| 看板柱状图有悬垂黑柱 | 背景轨道色 `#15202E` 比卡片底色更深 | 改为 `rgba(125, 149, 178, 0.12)` |
| 物理任务无变式题、其余任务变式为模板文案 | 种子数据缺失 | 补 6 道真实物理变式；任务 1/2 的 9 条「变式题 N：围绕该错题更换条件后重新求解」替换为真实题目（二次函数单调性 3 / 指数方程 3 / 三次函数极值 3） |

验证：12 个路由页面 0 网络异常 / 0 报错 / 0 横向溢出；页图 7/7 返回 200；待复习全学科 11=11、`math_high` 7=7、`physics_high` 2=2；手写笔记「识别 → 校对 → 入库 → 知识库可见」闭环通过（6 篇可预览，公式渲染正常）。
