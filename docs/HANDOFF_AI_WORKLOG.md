# 知阅启思 · AI 侧增量工作记录

> 本文只记录「在既有代码基础上我做了什么」，不重复原作者的架构设计与功能定义。
> 全部条目都有对应提交或可复现脚本。前端视觉与交互由另一个 AI 交付，见 §11。

## 0. 起点与边界

接手时仓库已有完整骨架：Java 后端（8 态任务状态机、JWT、MyBatis-Plus）、Python AI 微服务（OpenCV + PaddleOCR + FAISS + LangChain/LangGraph + 大模型）、Vue 前端（10 个页面）、Docker Compose。历史 47 次提交中，24 次为原作者。

我的提交：`e9eb09b`（12-12 01:18）加 `95f18e8`→`a7dc4cf` 共 22 次（12-12 18:17 至 12-13 19:40），全部为可验证的功能、修复或数据。

---

## 1. 让它真正能跑起来

| 问题 | 处理 |
|---|---|
| 本机无 JDK17/Python3.12 的配套环境 | 定位 `C:\Program Files\Java\jdk-17`、项目内 venv，固化启动脚本 |
| Windows 控制台 GBK 导致中文乱码 | `chcp 65001` + 启动脚本写 UTF-8 **带 BOM**（否则 PS 5.1 按 ANSI 读中文注释报「数组索引表达式丢失」） |
| Tomcat 起不来：`%TEMP%` 不可写 | 统一 `-Djava.io.tmpdir` 到仓库内可写目录 |
| Vite 只监听 `::1` | 记录为 `http://localhost:5173`（127.0.0.1 连不上） |
| 前后端共用回调密钥不一致 | `run_ai.py` 统一加载 `.env`，强制覆盖 `INTERNAL_SIGN_SECRET` |

## 2. 移动端可用（拍照即用）

- `UploadView.vue`：新增 `capture="environment"` 的相机输入（手机直接调后置摄像头），与相册/PDF 分开。
- `AppLayout.vue`：390px 断点下改为底部 tabbar（看板/上传/归因/复习/更多）+ 「更多」抽屉。
- 横向对比矩阵在窄屏被挤成一列：加 `min-width` + `nowrap`，改成**卡内横向滚动**，不撑破页面。

## 3. 知识包：24 → 30

新增 6 个学科包，均走同一流水线（`taxonomy.json → 卡片生成 → FAISS 索引 → SQL 种子`）：

| 学科 | 知识点 | 卡片 |
|---|---|---|
| 数字电子技术 | 45 | 283 |
| 模拟电子技术 | 45 | 283 |
| 大学物理 | 45 | 283 |
| 程序设计（C语言） | 38 | 230 |
| 高等数学 | 33 | 225 |
| 线性代数 | 24 | 168 |

- 索引每包独立，`build_index.py --multi-subject` 统一构建，p95 检索 < 50ms。
- 同步更新 `registry.json`、`seed_knowledge_full.sql`、`subject_config`，重启后端后 30 个学科可见。

## 4. 短信注册：从「日志模拟」到「手机真收」

- `AliyunSmsSender` 同时支持 `dysms`（短信服务）与 `dypns`（短信认证服务），后者个人资质免审核。
- `SmsProbeTest` + `docs/SMS_SETUP.md`，配置全部走环境变量。
- 踩平的三个坑：
  1. **接口域名**：dypns 必须打 `https://dypnsapi.aliyuncs.com/`，用 dysms 域名报 `Specified api is not found`。
  2. **编码**：`.env` 以 properties 读取时按 ISO-8859-1 解码，中文签名要写成 `\u6052\u521b\u8054\u4f17`，否则报「签名或者模版无效」。
  3. **模板变量**：模板含 `${min}`，调用必须带 `min` 参数。
- 结果：手机真实收到验证码，`/api/auth/code/sms` 返回 `code=0`，注册成功（userId=2）。

## 5. 视觉/解析：真卷从 0 题到可用

这是改动最集中的一块，全部有基准数字。

| 改动 | 效果 |
|---|---|
| 红笔标记按「列归属 + 题带匹配」 | 合成卷标记准确率 84% → **97.73%** |
| 作答行切分：缩进阈值改用题干高度 | 作答识别率 31.6% → **67.6%** |
| 栏检测改为竖向空白投影（gutter） | 页边手写不再误判双栏 |
| **按题号序列切题**（严格递增、跳号≤6、贴左栏） | 真卷 0→6、1→3/5/4/7 |
| **左侧 16% 窄条 2× 放大 OCR 补小字号题号** | real_0 6→**9**（Q1–Q9 连续）、R05 7→**8** |

- 触发策略：只有题号序列**出现断号**时才跑窄条 OCR，合成卷不受影响（P50 保持 1.06s）。
- 双栏：走产品 API 实测 `P02`/`P10` 均 6/6 题；先前判为「双栏失败」是跳过预处理的假阴性（预处理前两栏 x 投影粘连）。
- 修复的真 bug：
  - `ValueError: ... is not in list`（旧逻辑对切簇后重新 `.index()`）
  - 「二、填空题」被解析成第 2 题，整页吞成一题
  - `TextLine` 是 frozen dataclass，原地赋值抛 `FrozenInstanceError`

## 6. 双档解析：快档 / 精档（MinerU 支路）

项目对外承诺两条硬指标：**单页 P95 ≤ 30 秒**、**8 GB 单机、主线零 PyTorch**。
而版面与公式精读必须用视觉模型。所以这里不做「替换」，做「双档」——快档保承诺，精档给公式密集卷一条可选支路。

| 档位 | 链路 | 单页耗时 | 适用场景 |
|---|---|---|---|
| 快档 | OpenCV 预处理 + 本地 OCR + 启发式切题 | 合成卷 1.06 s，真卷数秒 | 日常刷题、课堂随拍 |
| 精档 | MinerU（版面 + 公式 + 阅读顺序）→ 结构化 → VLM 复核 | 60–180 s | 讲义、公式密集卷、需要 LaTeX 的题 |

实现要点：

- `ai-service/app/pipelines/mineru_adapter.py`：子进程调 MinerU，读回 `*_middle.json` 转成统一 blocks，带 `available()` 探测与 600 s 超时。
- `orchestrator`：`parseMode=precise` 且 MinerU 可用才走精档，**任何异常自动回退快档**，主链路不受影响；非法 `parseMode` 一律回落 `fast`。
- 多页一次性进同一子进程（模型加载约 60 s，逐页调用会每页重付一次加载成本）。
- 依赖隔离：MinerU 装在独立 venv（`mineru2-venv`），不进主线 `requirements`，保证镜像仍是轻量 ONNX 栈。
- 前端：上传页「解析档位」下拉（快档 · 本地 OCR / 精档 · 视觉模型逐题精读），选择结果落库到 `pipelineVersion`。
- 说明文档：`docs/PRECISE_PARSE_MINERU.md`。

实测（同一张公式密集卷）：

| 模式 | 单页耗时 | 题数 | 平均置信 | LaTeX 条数 |
|---|---|---|---|---|
| 快档 | 约 1–3 s | 10 | 33.9 | 0 |
| 精档（MinerU 直跑） | 99.6 s | 5 | 64.6 | 有 |
| 精档（hybrid：MinerU + VLM 复核） | 84.4 s（单页）/ 176.2 s（两页） | 4 / 9 | 45.8 / 79.8 | 6 |

这组数字是「双档」存在的理由：**精档不是为了更快，而是为了在公式场景把置信度和 LaTeX 覆盖率拉起来**；快档则保证 90% 的日常场景不超时。

## 7. 学情与报告：把「做了但没接」的接上

- **可校准预测 + 反事实沙盘**：90% 区间、ECE 校准、`补哪三块能涨多少`，接入看板。
- **90 天热力图**（`StudyHeatmapCard`）：13 周 × 7 天，五级色阶。
- **多卷成长对比**（`ExamComparisonCard`）：正确率/掌握度/错误结构横向比对 + 考前冲刺清单。
- **结论回原卷**：归因卡片可跳回原卷对应题框高亮。
- **报告可读化**：新增 `JsonText`，把 `{"claim_id":"c1",...}` 渲染成 `c1 → CHK-0031、CHK-0032`，实测原始 JSON 片段 8 处 → **0 处**。

## 8. 安全与工程

- 关闭 Spring 默认安全用户（启动日志不再打印 `Using generated security password`）。
- CORS 改为可配置 `app.cors.allowed-origins`（默认 localhost + 192.168.* + 10.*），内网手机可访问。
- 客户端断开不再刷 100+ 行 ERROR 堆栈（处理 `AsyncRequestNotUsableException`）。
- 上传文件名 300 字符导致 500：新增 `safeName()` 截断。
- 测试环境隔离短信通道（`provider: log`），`mvn test` 不再打真实网关。
- 401 不再暴露 axios 原文，改为内联中文原因；令牌失效统一回登录页。

## 9. 验证体系（可复现）

`tools/` 下新增：

| 脚本 | 作用 |
|---|---|
| `benchmark_vision.py` | 合成卷基准：题号 F1 / 红笔 / 字符召回 / 耗时 |
| `evaluate_real_pages.py` | 真卷批量评估 + 画出切题框 |
| `e2e_live.py` | 11 步全链路（登录→上传→解析→归因→报告→复习卷→热力图） |
| `probe_edges.py` | 边界探针（越权、空文件、非法学科、分页夹紧） |
| `make_answered_samples.py` / `benchmark_handwriting_text.py` | 带作答样本生成；真实手写（CROHME/CASIA）对照基准 |

当前基线：

```
合成 10 页：题号 F1 1.0 · 红笔 97.73% · 字符召回 99.19% · P50 1.06s
6 页真卷：合计 31 题（最难的满页手写页 Q1–Q9 连续）
测试：后端 120（1 skip）· AI 164 · 前端 32
```

## 10. 还没做的

- 前端视觉统一：看板已定稿，其余四页待铺开（计划见 §11.6）。
- 双栏真卷只有 2 张，样本仍少。
- `R03` 第 6 题、`R04` 的 Q10（作文标题误判）。
- 真实手写公式识别仍弱（CROHME 字符召回 49.6%），中文手写行 92.9%。

---

## 11. 前端交付（视觉与交互）

> 本节由前端 AI 补充。改动落在 `C:\Users\Cypress\ruanjianchuangxin\ocrstudy\frontend`，与本文所在副本 `2026ocrstudy\ocrstudy` **尚未合并**，合并时以该目录为准。
> 验收方式为「`vue-tsc` 类型检查 + 真浏览器逐页实测」，未跑 vitest 单测。

### 11.1 设计系统

| 层 | 文件 | 改了什么 |
|---|---|---|
| 令牌 | `src/styles/tokens.css` | 圆角从 10/16/28/32 收敛为 3/6/10/14/18 + `--radius-pill`；新增 `--paper-grain`（SVG feTurbulence 纸纤维）；字体栈补 `Noto Sans SC` / `Source Han Serif CN` / `Noto Serif CJK SC` |
| 全局 | `src/styles/main.css` | 补齐全局原本缺失的 `.box-head` / `.box-title` / `.box-sub` / `.table-card` / `.table-scroll`（真实缺陷：图表小标题与表格滚动区此前完全没有样式）；Element Plus 圆角统一到 6/14px；eyebrow 改 11px + 朱红方块前缀 |
| 动效 | `src/styles/motion.css`（新） | 页面转场、聚光、磁吸、倾斜、扫光、纸纹漂移等 keyframes；`prefers-reduced-motion` 下全量降级 |
| 组合式 | `src/composables/useMotion.ts`（新） | `useCountUp` / `useMagnetic` / `useTilt` / `useCardSpotlight` / `useScramble` / `reduceMotion` |

### 11.2 布局骨架：左栏 → 顶栏 → 浮动文件夹

原 240px 固定侧栏整体移除，换成**单行顶栏**（品牌 / 搜索 / 学科 / 状态 / 用户）+ 一枚**可拖拽的浮动文件夹菜单**。

| 文件 | 说明 |
|---|---|
| `layouts/AppLayout.vue` | 顶栏重写；`/dashboard` 顶栏自动转深色（`topbar--dark`），其余页面保持纸白；全站只保留 `.main-canvas` 一个纵向滚动容器 |
| `components/design/FolderNav.vue`（新） | 8 个入口扇形展开；拖拽用 window 级指针事件，位置持久化到 `zhiyue_folder_nav`；右键隐藏、右缘标签可恢复（`zhiyue_folder_nav_hidden`）；浅色页自动切纸白皮肤（`is-light`） |
| `components/vue-bits/*.vue`（新） | 取自 vue-bits.dev 注册表的 `CursorGrid`（需把 Vue 3.5 的 `useTemplateRef` 改回 `ref`）、`StarBorder`、`GradualBlur` |

### 11.3 看板（当前唯一深色页）

从「四宫格 KPI 后台」重排为一页纵向叙事，再演进为夜色版：

| 区块 | 做法 |
|---|---|
| Hero | 星空 WebGL 背景（`Galaxy.vue`，纯 WebGL2、零依赖，离屏或页面隐藏时停 rAF）+ 纸白超大数字 + 朱红印章（错位撞色） |
| 主数字 | 灌墨式：同一串数字叠两层，底层按掌握度用 `clip-path: inset()` 裁切 |
| 分界 | 两行反向滚动字带（`ScrollVelocity.vue`，零依赖，悬停暂停、边缘渐隐） |
| 主叙事 | 五屏横向转盘（`BendCarousel.vue`）：今日摘要 / 错因结构 / 最弱考点 / 待复习 / 成长档案；滚轮、←→、点数字直达，内容超屏时先滚内容再翻页 |
| 台账 | 待攻克知识点表保留，标题右侧「查看最近一次归因」直达 |

新增组件：`OrbitRing` / `DataWheel` / `BendCarousel` / `Galaxy` / `ScrollVelocity` / `ThoughtLine` / `MaskCard`。
图表统一收进 `src/utils/chart.ts`（`CHART_INK` + `paperTheme` + `nightTheme` + `initChart` + `autoResize`），四处图表（看板柱/线、成长双轴、画像雷达、知识图谱）共用一套配色与自适应策略；柱图加背景轨道条与自绘 tooltip，折线只聚焦「综合 + 最弱」两条实线。

### 11.4 登录页

朱红印章替换黑方块；两行标题逐行揭示；hero 背景接 `CursorGrid`（鼠标划过才亮）；卡片轻微倾斜 + 演示按钮磁吸。

### 11.5 交付验证

| 项 | 结果 |
|---|---|
| `npx vue-tsc --noEmit` | 多轮 EXIT=0 |
| 浏览器实测 | 1285 / 1440 两档；`/dashboard` `/knowledge` `/login` `/chat` 均正常，无横向溢出 |
| 工程修复 | `vite.config.ts` 加 `server.watch.ignored`，避免编辑器原子写临时目录把 dev server 打挂（`EBUSY ... watch`） |
| 已知遗留 | 成长档案片内仍是浅色卡片（只改了片底）；`DataWheel.vue` 已无引用；上传/复习/知识库/画像四页尚未套统一语言 |

### 11.6 其余页面统一的计划（未执行）

先抽三个公共组件再逐页铺开：`PageHeader`（报头：朱红小方块 + 竖线 + 元信息 + 右侧动作）、`SectionLabel`（朱红方块 + 标题 + 右侧一句说明）、`Figure`（大数字 + 单位 + 脚注）。

三条硬规则：① 每页只有一个 72–120px 的视觉锚，其余字号退到 20/13/11.5 三档；② 全页最多一张卡片，其余用通栏细线 + 留白分组；③ 朱红只承载「问题 / 待办」一个语义。

星空、转盘、霓虹撞色属于深色页专属；浅色页改用「纸质印刷」语言（细线、留白、疏排表格），不搬发光特效。
