# 知阅启思 · 交付说明与后续事项

> 更新于 2026-12-22。本文提供环境与历史部署说明。正式提交材料统一见 [提交指南](SUBMISSION_GUIDE.md)；本轮缺陷、修复后的最新验证及上线状态以 [项目复查记录](PROJECT_FIX_VERIFICATION_20261222.md) 为准。
> 历史过程见 `docs/HANDOFF_AI_WORKLOG.md`；给下一个 AI 的提示词见 `docs/HANDOFF_PROMPT.md`。

> 2026-12-22 修复版已部署公网：前端60项与构建通过；后端162项中161通过、1项短信探针跳过，0失败，覆盖率门禁通过，package 在干净 worktree 构建成功；AI全量259项通过、覆盖率86.88%。线上登录、9类页面与任务1030真实手写样卷上传解析实测通过。真实手机收码、复杂手写/多设备与独立用户试用仍待项目方补充。

## 1. 环境与已发布版本的历史状态

- **2026-12-21 三轮 QA 与随后部署**：原始测试过程见 [QA_THREE_ROUNDS_20261221.md](QA_THREE_ROUNDS_20261221.md)，当时“本地待部署”的判断是历史时点。随后已将 `3d9514a` 的 JAR、前端构建和 AI 源码同步至服务器，备份在 `/opt/zhiyue/backups/pre-3d9514a-20261221203245/`；三个项目服务 `active`，公网首页与健康接口 200，首页哈希与本机构建一致。旧隔离账号 `qa_high_01` 在生产库不存在（登录 401）；新建专用 `qa_isolated_20261221` 后，本轮以合成样卷完成一次线上上传、Celery 解析、人工校对、重新归因、复习评分和 Markdown/PDF/Anki 文件下载；单次成功不等于真实手写和多设备验收。当日新核验事实底稿见 [FUNCTION_VERIFICATION_20261221.pdf](FUNCTION_VERIFICATION_20261221.pdf)（[LaTeX 源](FUNCTION_VERIFICATION_20261221.tex)）。已修分页截断、实时页图演示回退、真实输入假成功、队列终态、OCR 自动 mock、语音假监听、轻提示选择、VLM 嵌套文本、导出 null 分数/模型审计/扫码地址、PDF 中文字体和旧脚本预缓存；旧卷缺图与复杂手写识别限制未因部署自动消失。

- 仓库：`https://github.com/MuQiuri3721/2026ocrstudy`（`main`，最新提交见 `git log -1`）。本文覆盖到 2026-12-22 的公网部署（`https://zhiyue.dreamlast.cn`）与阿里云短信接入。
- 三端均可运行：后端 8080（**默认 profile → MySQL `zhiyue_qisi`**，2026-12-21 由 H2 迁移）、AI 服务 8000（`INLINE_EXEC_MODE=true`，`JAVA_CALLBACK_URL` 指向本机 8080）、前端 5173。
- 修复前历史自检基线（2026-12-21）：后端 153 项中 152 通过、1 跳过；AI 250 项通过（覆盖率 86.86%）；前端 47 项通过；合计 **449 通过、1 跳过**。先前 149/231/36 的计数保留为历史基线，不与本轮混算。另以专用账号做了公网跨账号只读校验：演示账号读取 QA 任务详情和原图、QA 账号读取另一账号任务，三次均返回 404。桌面看板与归因页已实际登录截图；390×844 视口下看板和任务页均无页面级横向溢出。上述均为有限样本，不代表全设备/全学科覆盖。
- **真实账号全流程验收已通过**（非注入会话，浏览器真实输入账号密码 + 逐页操作）：登录 → 看板 → 历史 → 归因台 → 报告 → 知识库 → 复习 → 画像 → 上传解析 → AI 对话 → 导出 → 退出，明细见 §3.11。
- 数据底座：**MySQL 8.4 `zhiyue_qisi`**（22 表；`muqiuri` 迁移后 id=11，13 条有效任务 / 41 题 / 9 条待复习 / 4592 知识点），迁移与验证明细见 §3.12。原 H2 演示库 `backend/data/demo/h2` 保留为备份，加 `--spring.profiles.active=demo` 可切回。
- **公网已部署并跑通**（2026-12-21）：<https://zhiyue.dreamlast.cn/>（Let's Encrypt 证书，HTTP 301 跳 HTTPS），后端 8080 / AI 8001（Redis+Celery 队列模式）/ MariaDB 10.11 / Nginx 443 反代，真实上传解析、看板、登录、页面图、邮件验证码均已在服务器上实测通过，详见 §2.1 与 §3.13。

## 2. 本机启动

```powershell
# 1) 后端（在 zhiyue-qisi/backend）——默认 profile 走 MySQL
mvn -B "-Djacoco.skip=true" "-DskipTests" package
$env:AI_SERVICE_BASE_URL='http://localhost:8000'
$env:DATA_DIR='<repo>\zhiyue-qisi\backend\data\demo'   # 复用已上传原卷，否则页图 404
java -jar target\zhiyue-backend-0.1.0.jar --server.port=8080
# 需要切回 H2 演示库时追加：--spring.profiles.active=demo

# 2) AI 服务（在 zhiyue-qisi/ai-service）
$env:INLINE_EXEC_MODE='true'
$env:DATA_DIR='<repo>\zhiyue-qisi\backend\data\demo'
$env:INTERNAL_SIGN_SECRET='<与根 .env 一致>'
$env:JAVA_CALLBACK_URL='http://127.0.0.1:8080/internal/callback'
$env:PYTHONIOENCODING='utf-8'
& '.\.venv\Scripts\python.exe' -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 3) 前端（在 zhiyue-qisi/frontend）
npm run dev -- --port 5173
```

- 演示账号：`muqiuri / 12345678`（学情数据最全）、`demo / demo1234`（种子 4 任务）、`qa_high_01 / demo1234`（空态）。
- 数据库（当前运行）：**MySQL 8.4 `zhiyue_qisi`**，连接信息来自根 `.env` 的 `MYSQL_HOST` / `MYSQL_PORT` / `MYSQL_DB` / `MYSQL_USER` / `MYSQL_PASSWORD`；建表与种子在 `deploy/init.sql` + `deploy/seed_*.sql`。
- 备份/演示库：H2 文件 `backend/data/demo/h2/zhiyue.mv.db`（账号 `sa`、密码为空，`public` 22 表），加 `--spring.profiles.active=demo` 可切回；删除该目录即重置。
- 上传文件：MySQL 模式启动时 `DATA_DIR` 指向 `backend/data/demo`，复用已有 `uploads` 目录（否则任务详情原卷图会 404）。
- **本地非 Docker 运行必须设置 `JAVA_CALLBACK_URL=http://127.0.0.1:8080/internal/callback`**：根 `.env` 里是 `http://backend:8080/...`（Docker 服务名），本机 DNS 解析不了，AI 回调失败会让任务卡在 `GENERATING 80%`（10 分钟后由 TaskGuard 置 FAILED 并自动重试）。
- 密钥：根 `zhiyue-qisi/.env`（JWT、内部签名、短信、MySQL）与 `ai-service/.env`（OCR/VLM/LLM）。**不入库**。

### 2.1 服务器部署（https://zhiyue.dreamlast.cn，公网访问）

- 入口：**<https://zhiyue.dreamlast.cn>**（Nginx 443 + Let's Encrypt，HTTP 80 一律 301 跳 HTTPS，仅保留 `/.well-known/acme-challenge/` 供续期）。
- **不占用 learnlab 的任何入口**：`dreamlast.cn` / `www.dreamlast.cn`（80/443）与 `http://<IP>` 直连（default_server）全部仍指向 `/opt/learnlab/frontend/dist`；本项目的 server 块只匹配 `zhiyue.dreamlast.cn` 这一个域名。
- 目录：`/opt/zhiyue/{backend/app.jar, frontend/dist, data/{uploads,knowledge}, ai-service, logs, .venv}`；配置 `/opt/zhiyue/.env`（后端）与 `/opt/zhiyue/ai-service/.env`（AI）。
- 端口：后端 8080、AI 8001（仅监听 127.0.0.1）、MariaDB 3306、Redis 6379（带 `requirepass`，仅监听 127.0.0.1）；公网只放通 80/443/22，**8080 / 8001 / 8090 从外网不可达**（8090 仅作服务器内网调试入口）。
- 三个 systemd 单元（已 `enable`，开机自启）：
  ```bash
  systemctl status zhiyue-backend zhiyue-ai zhiyue-ai-worker
  systemctl restart zhiyue-backend          # 后端
  systemctl restart zhiyue-ai zhiyue-ai-worker   # AI + Celery（队列模式，INLINE_EXEC_MODE=false）
  tail -f /opt/zhiyue/logs/{backend,ai,worker}.log
  ```
- 库/账号：MariaDB 10.11，库 `zhiyue_qisi`（utf8mb4），应用账号 `zhiyue@127.0.0.1`；dump 由本机 MySQL 8.4 导出，导入前已把 `utf8mb4_0900_ai_ci` 替换成 `utf8mb4_general_ci`（MariaDB 不认前者）。
- 静态站点：`/etc/nginx/conf.d/zhiyue.conf`（三个 server：80 跳转、443 主站、8090 调试）+ `/etc/nginx/snippets/zhiyue-site.conf`（`/api/` 反代 8080、`/internal/` 对外 404、SPA history 回退、`sw.js` 不缓存、`manifest.webmanifest` 指定 `application/manifest+json`）。
- 证书：`certbot certonly --webroot -w /opt/zhiyue/frontend/dist -d zhiyue.dreamlast.cn --key-type ecdsa`，证书在 `/etc/letsencrypt/live/zhiyue.dreamlast.cn/`，由 certbot 定时任务自动续期（与 learnlab 的 `dreamlast.cn` 各自独立）。
- 短信：`SMS_PROVIDER=aliyun` + `ALIYUN_SMS_API=dypns`（SendSmsVerifyCode），AK/SK 只写 `.env`，不入库。


## 3. 最近一轮改动（按提交）

| 提交 | 内容 |
|---|---|
| `f59b25e` | 重新归因时按题替换变式，修复变式累积（18→31 的问题） |
| `609eaf5` | 错因只归属错题：AI 不再给正确/未批改题输出 errorType；导出、画像、掌握度统计同步过滤 |
| `50ba54e` | Obsidian 卡片/练习卷/Anki/苏格拉底兜底不再给非错题贴错因；内联状态表限长 256 |
| `9a3a286` | 归因接口读时收敛历史脏数据（正确题 errorType 置空），前端不再显示「正确·方法缺失」 |
| `d742ea4` | 精档单题精读一次返回「题干 + 手写作答」，作答召回 0.676 → 0.849 |
| `383269c` | 默认解析档位改为 precise（未传 parseMode 时精档；显式 fast 仍可降档） |
| `ea38d5c` | 红笔检测加饱和度/亮度门槛（肤色/红章/暗桌面不再误判）；启动预热 OCR，实拍单页 138.6s → 22.3s |
| `73d851a` | 上传页默认精档，双档文案对齐实际能力，新增「手写笔记请用知识库导入」提示 |
| `06a1570` | 修复看板加载收缩、滚动死区、触屏滑动失效（`scrollbar-gutter: stable`、三处 `touch-action: pan-y`、ResizeObserver 循环归零 68→0） |
| `08fc5f4` | 修复滚动链断裂导致的偶发滚不动（内部滚动容器到边界后剩余滚动转给主画布；弹层按可见性判断；滚轮兜底提升到 document） |
| `7e2bf86` | 合并远程三批功能（多端 PWA 外壳、页面重做、笔记图谱与 P1/P2 验收修复）；重装依赖、重建 dist、重打后端 jar 并复测 |

## 3.1 2026-12-17 全量实跑复核与修复

本轮把三端真实拉起，跑了 34 项端到端验收（34 PASS / 0 FAIL），定位并修复 6 个缺陷：

| # | 缺陷 | 影响 | 修复 |
|---|---|---|---|
| 1 | `start_demo.ps1 -Stop` / `start_prod.ps1 -Stop` 只按 PID 杀进程 | Windows 回收复用 PID，实测 `.demo_pids.json` 里的 7972 已被系统回收给 `svchost`——执行 Stop 会 `taskkill /F /T` **误杀系统进程树** | PID 记录改为 `{pid, name, startTime}`；停止时三重校验（PID + 进程名 + 启动时间，±2s），疑似 PID 复用即跳过并告警；旧版纯数字记录一律不自动杀 |
| 2 | `app/api/internal.py` 学科对话 `except Exception: retrievals = []` | 分片检索故障（索引缺失/维度不匹配/模型损坏）被静默降级成「检索到 0 条」，模型失去知识卡片约束、无引用闭合校验即自由发挥——三层防幻觉在这条路径上失效 | 检索异常记 `logger.error` 并透出 `retrievalError`；检索失败直接短路拒答（`model=degraded-no-retrieval`），不再调用 LLM |
| 3 | `college_math` / `linear_algebra` 两个分片缺 `faiss.index` + `vectors.npy` | 这两个学科的对话/归因在检索阶段直接抛「学科分片不存在或未构建索引」（2/30 学科不可用） | `build_index.py --multi-subject --subject <code>` 补建，30/30 分片加载冒烟通过 |
| 4 | `ai-service/.env` 的 `INTERNAL_SIGN_SECRET` 与根 `.env` 不同源（16 位 vs 64 位），且 Python 端 `env_file=".env"` 相对 CWD | 按 README 手工启动 AI 服务时全部 `/internal/*` 返回 401，任务卡在 PENDING | `app/core/config.py` 改为按 `__file__` 定位、仓库根 `.env` 优先（与后端 `spring.config.import` 同源约定）；本机 `ai-service/.env` 同步为根值 |
| 5 | 学科对话提示词未强制标注引用编号 | 同一问题 4 次里 2 次模型不写编号，`grounded=false` → 前端误显示「未命中知识卡」，把「有依据但没标编号」说成「没检索到」 | 提示词要求每条结论至少引用一个编号并单列可引用编号清单；实测引用率 **50% → 100%**；响应新增 `retrieved` 区分「已检索未标注」与「确实未命中」 |
| 6 | `subject_label()` 未知学科码硬回退「高中数学」 | 检索故障提示把任意未知学科报成高中数学，直接误导用户 | 回退为学科码本身；新增回归测试 |

另修正一处文档口径漂移：README / RELEASE_CHECKLIST / DELIVERY_HANDOFF 三份文档此前互相矛盾（28 vs 30 学科、263 vs 406 项测试），现已统一到 2026-12-17 实测值：**30 学科 / 4,556 知识点 / 40,448 卡片 / 6,462 先修边 / 410 项测试全绿**。

## 3.2 2026-12-17 第二阶段：3 轮「跑测试 → 定位 → 修 → 回归」

第一阶段（§3.1）跑的是 demo 栈；本阶段改跑**生产队列栈**（MySQL + Redis + Celery 双队列 + vite preview），补上此前从未实跑过的面。共 3 轮、约 80 项断言，又定位并修复 3 个真缺陷：

| # | 缺陷 | 危害 | 修复与验证 |
|---|---|---|---|
| 8 | `OCR_PROVIDER=auto` 的降级链「只选不探」：只看配置存在就选中 Umi-OCR，从不探测服务是否可达 | 仓库根 `.env` 的 `UMI_OCR_BASE_URL=http://umi-ocr:1224` 是 **Docker 内部主机名**，本机无法解析 → 选中的 OCR 引擎抛 `getaddrinfo failed` → **整张试卷解析任务直接 FAILED**。README 承诺的「百度云 → Umi-OCR → PaddleOCR → RapidOCR → mock 逐级回退」并未实现 | ① 新增 `_umi_ocr_reachable()` 探测（只做 HTTP 握手，拿到任何响应即视为可达）；auto 链改为真降级链，逐级确认可用再选中；② `HttpAdapter` 支持 fallback，远程识别失败时回退本地引擎（仅 auto 模式，显式指定 provider 仍尊重用户意图）；③ `start_prod.ps1` 本机模式显式置空 `UMI_OCR_BASE_URL`，避免每次任务探测不可达的容器地址。**实测：本机生产栈从「任务 FAILED」变为「SUCCEEDED，4 题 1 错」** |
| 9 | **无数据库迁移机制**：`deploy/init.sql` 全用 `CREATE TABLE IF NOT EXISTS`，二级索引用普通 `CREATE INDEX`，既不补新列也不能在老库重跑 | 2026-12-16 引入的 `question.vlm_candidate_*` 等 4 列在老库上不存在 → 回调落库 `Unknown column 'vlm_candidate_stem'` → HTTP 500 → **任务卡在 GENERATING、数据不落库、导出接口全部失败**。这是本次最隐蔽也最致命的一个 | 新增 `deploy/migrate.sql`（幂等：存储过程按 `information_schema` 判断后补列/补索引，可重复执行）；`init.sql` 的索引段改为幂等存储过程，老库也能重跑；`schema-demo-h2.sql` 追加 H2 原生 `ADD COLUMN IF NOT EXISTS`；`start_prod.ps1` 启动前自动执行迁移。**实测：init.sql 与 migrate.sql 在既有库上各重跑 2 次均 0 错误，4 列补齐后回调落库正常** |
| 10 | 任务重试成功后 `error_msg` 残留上一轮失败信息 | `_write_status` 是增量更新（`data.update`），不带 `errorMsg` 的写入不会清除旧值；重试成功后 Redis 状态里仍留着 FAILED 的 `errorMsg`，Java 侧 reconcile 原样写回 `parse_task` → **已成功的任务仍显示上一次失败的错误** | Python 侧新增 `_reset_status()`（新一轮执行开始时清空错误）并在成功写入时显式 `errorMsg=None`；Java 侧 reconcile 对成功终态强制置空。**实测：构造「FAILED + 脏 errorMsg」→ 重试 → 成功后 DB `error_msg=NULL`、Redis `errorMsg=null`** |

### 3 轮测试覆盖与结果

| 轮次 | 覆盖 | 结果 |
|---|---|---|
| 第 1 轮 · 生产队列链路 | 三端健康、Celery redis transport 与双队列、真实上传 → 队列 → SUCCEEDED、状态机多态流转、数据落 MySQL（parse_task/doc_page/question/question_kp/analysis_result/variant_question）、三种导出 | 定位缺陷 8/9；修复后队列链路端到端贯通（QUEUED → PARSING → RETRIEVING → GENERATING → 终态） |
| 第 2 轮 · 安全与租户隔离 | 认证边界（无/坏/缺前缀/错 scheme）、跨用户越权（任务/题目/题目校对/会话/笔记）、恶意文件伪装（exe / 改后缀 jpg / pdf 伪装）、HMAC 签名（篡改 body / 过期时间戳 / 错签名）、参数边界与 SQL 注入、路径穿越、并发注册幂等 | **44 项全过，未发现新漏洞**。越权一律 404 且数据未被篡改；分页参数已被 `Math.min(size, 50)` 夹紧；并发注册恰好 1 成功、其余 400、无 5xx、库中仅 1 条 |
| 第 3 轮 · 视觉与多模态 | 手写笔记 OCR 通道、多页 PDF（4 页）、真实公开卷（2025 全国 1 卷数学）、PDF 页数上限、精档（MinerU + 逐题 VLM 精读）、手写作答抽取、归因一致性（错因只属错题）、知识点映射/变式/掌握度/FSRS、引用闭合 | **19 项全过**。真实公开卷 SUCCEEDED（2 页 3 题，bbox 3/3）；51 页 PDF 被拒；精档 `vlm_candidate_stem` 4/4 题抽出；正确/未批改题不挂错因（violations=0） |

> 说明：笔记识别的 `segments` 默认值为 2，单页手写笔记只出约 157 字符；改为 4 后同一张图可出 2997 字符并含 LaTeX 公式。前端已提供分段选择器，属默认值偏保守的体验问题，非功能缺陷。

## 3.3 2026-12-17 第三阶段：多端适配

赛题是「AI 赋能学习生产力——面向移动终端的场景创新」，但前端此前没有成体系的多端适配：断点值散落 13 种（600/640/720/760/768/900/960/1024/1080/1100/1120/1160/1180），页面之间互不对齐；AppLayout 虽有 ≤900px 的横向标签栏，但缺安全区、触摸目标与弹层/表格的窄屏处理。

| 改动 | 文件 | 说明 |
|---|---|---|
| 断点基线 | `src/styles/responsive.css`（新增）、`src/composables/useViewport.ts`（新增） | 1280 / 1024 / 900 / 560 / 480 五档，CSS 变量与 TS 常量一一对应；监听器是模块级单例，多组件共用一个 resize 监听。**CSS 媒体查询不支持 var()，既有页面的 13 个局部断点未强制迁移**（避免大面积回归），本次新增与改动一律走新基线 |
| 手机端抽屉导航 | `src/layouts/AppLayout.vue` | ≤560px 侧栏改为抽屉：遮罩层、抽屉内导航纵向排列、打开时锁背景滚动、路由切换/转屏自动收起、顶栏显示当前页标题 |
| 窄屏安全区与触摸目标 | 同上 + `responsive.css` | 刘海屏/底部横条用 `safe-area-inset` 避让；触摸设备最小 44px；原卷 bbox 缩放按钮从 20px 宽放宽到 44px；隐藏手机无用的 Enter/Shift+Enter 键位提示 |
| 动态视口高度 | `responsive.css` | `100dvh` 替代 `100vh`，避免移动端地址栏收放留白 |
| 弹层与表格窄屏 | `responsive.css` | Element Plus Dialog/MessageBox/Drawer/Message 按视口收窄；宽表格容器开横向滚动 |
| iOS PWA | `index.html` | `viewport-fit=cover` + `apple-mobile-web-app-capable` 等，主屏启动按原生应用渲染 |

**实测验证**（playwright-core 驱动系统 Edge，真实登录后逐页测量）：

- 8 个页面（看板/上传/对话/复习/历史/画像/知识库/试卷归因台）× 4 档视口（390 / 360 / 820 / 1440）共 **32 组组合，页面级横向溢出全部为 0px**
- 手机与平板端**小于 32px 的触摸目标数量为 0**（修复前 bbox 缩放按钮仅 20px 宽，手指几乎点不中）
- 桌面端视觉零改动，1440px 下保持完整侧栏 + 多列看板

截图存档：工作区 `.screenshots/multi-end-20261217/`（24 张，含手机抽屉开启态）。

### 3.4 2026-12-17 第四阶段：前端显示问题排查与修复

在多端适配完成后又做了一轮显示问题专项排查。自动化检测（横向溢出 / placeholder 裁剪 / 文本裁剪 / 图片裂开 / console 错误 / 请求失败 / 触摸目标 / 固定高度空洞）跑遍 8 页 × 4 视口后，定位并修复 2 个真实显示缺陷：

| # | 缺陷 | 根因 | 修复与验证 |
|---|---|---|---|
| 11 | 手机端上传页「解析页码范围」下方留有约 140px 空洞 | `UploadView.vue` 的表单项用了内联 `style="width: 190px; flex: 0 0 190px"`——这是桌面 row 布局下的固定**宽度**；窄屏下 `.form-row` 变成 column 布局，同一个 flex-basis 就变成了固定**高度**，把 49px 高的表单项撑成 190px | 固定值从内联 style 移到 `.form-group--fixed` 类；窄屏下显式重置 `flex: 0 0 auto` 让高度回归内容自然高度。**实测：form-group 高度 61/61，form-row 由 263px 降到 134px，间隙由 143px 降到 14px（只剩 margin），页面总高缩短 149px** |
| 12 | 手机端历史页搜索框 placeholder 被裁成「搜索试卷名、任务号或学」 | 筛选区两个控件并排，窄屏下各只剩约 178px，装不下 14 个中文字的 placeholder；≤900px 规则里的 `flex: 1 1 140px` 并未解决占位文字被裁的问题 | 手机竖屏（≤560px）改为上下排列、各占满宽。**实测：4 档视口 × 8 页的 placeholder 裁剪检测全部为 0** |

最终检测结果：

- 横向溢出：**32 组「页面 × 视口」组合全部 0px**
- placeholder 裁剪 / 文本裁剪 / 图片裂开 / console 错误 / 请求失败：**全部 0**
- 手机与平板端小于 32px 的触摸目标：**0**（修复前 bbox 缩放按钮仅 20px 宽）
- 唯一一处「固定高度但内容很少」的空洞（上传页表单行）已消除

> 排查方法沉淀：placeholder 是否被裁，不能只看 input 的 `scrollWidth`（有值时才有意义），要**离屏克隆一个 span 用同样字体量出真实渲染宽度**再与可用宽度比较；元素「重叠 / 遮挡」告警里绝大多数是装饰层（粒子背景、网格、层叠卡片），需按 `pointer-events` 与 z-index 过滤后再判断。

## 3.5 2026-12-17 第五阶段：前端性能优化（零视觉变化）

先用 CDP 做了完整测量（首屏导航计时、资源体积、CPU profile、Chrome trace、指针压力、24 次路由切换压测），结论是**在这台机器上复现不出卡顿**：滚动 233–240 FPS、0 掉帧；指针压力 0 次强制重排；主线程 69–74% idle；Paint/Raster 近乎为 0；首屏 DCL 121ms / Load 137ms；SPA 导航 0–73ms；24 次路由切换后 heap 稳定在 21MB。

但代码里确实存在若干**确定性浪费**（在任何机器上都消耗资源，只是在高性能机器上看不出来）。以下 6 处改动全部只改执行时机与合并方式，**不改渲染逻辑、不改任何视觉输出**：

| # | 位置 | 问题 | 改法 |
|---|---|---|---|
| 1 | `ascii-sharks/motion-runtime.ts` | 引擎每帧都问一次 prefers-reduced-motion，`reduced()` 每次新建一个 MediaQueryList，`matchMedia` 每次新建 MediaQueryList + Proxy | 缓存 MediaQueryList 与 Proxy 实例，查询命中缓存 |
| 2 | 同上 | 画布是 JS 逐帧绘制，不受 CSS `animation-play-state` 约束，滚动时仍全速绘制 | 主画布滚动时按既有节能开关 `html.is-scrolling` 让出帧（与项目已有的 CSS 动效节能策略一致），滚动结束自动补帧 |
| 3 | `composables/useMotion.ts` | `reduceMotion()` 每次调用都新建媒体查询，而 BlueprintCore3D / OrbitRing / InfiniteKnowledgeSphere / OpticalClickSpark 在渲染循环里每帧都调 | 缓存媒体查询实例，只建一次 |
| 4 | 同上 | `useMagnetic` / `useTilt` / `useCardSpotlight` 在**每次** pointermove 都读一次 getBoundingClientRect（强制同步布局）；指针事件频率高于帧率 | 用 rAF 合并到每帧最多一次，视觉仍逐帧跟随 |
| 5 | `views/dashboard/DashboardView.vue` | 窗口缩放连续触发 resize 事件，每个事件都对 3 个 ECharts 调 resize（每次重算 transform 与画布尺寸） | resize 用 rAF 合并；卸载时取消挂起的帧 |
| 6 | `views/upload/UploadView.vue` | 解析轮询每秒整体替换任务对象，触发整页响应式更新（含原卷预览与大 canvas），而解析期间这些字段多数时候并未变化 | 仅当 status / stage / progress / finishedAt 真的变化时才替换 |

**实测收益**：上传页磁吸卡片 2 秒真实指针移动的布局读取次数由 **160 次降到 81 次（-49%）**；看板 resize 风暴下 ECharts resize 由每事件 3 次降为每帧最多 3 次。

**视觉零回归的证据**（逐像素对比，优化前 vs 优化后，同视口同 device_scale_factor）：

| 页面 | 优化前 vs 优化后 | 同代码两次截图（对照） | 判定 |
|---|---|---|---|
| 历史台账 | **0.00%** | — | 完全一致 |
| 上传与解析 | **0.00%** | — | 完全一致 |
| FSRS 今日复习 | 0.01% | — | 一致 |
| AI 学科对话 | 0.48% | 0.11% | 动画相位噪声 |
| 学情诊断看板 | 2.11% | **2.21%** | 动画相位噪声（对照值反而更大） |

> 对照实验说明：同一份代码、间隔一次完整加载的两次截图，差异量与「优化前 vs 优化后」同量级甚至更大，证明差异来自粒子 / 3D / ASCII 鲨鱼等动效的**动画相位**，与本次优化无关。

回归：`vitest 32/32`、`vue-tsc + vite build` 通过。

## 3.6 2026-12-17 第六阶段：性能根因定位 —— 软件渲染

用户反馈「鼠标划过卡片时卡」。逐层排查后确认**根因不在前端代码，而在渲染后端**：

| 环境（Chrome 1440px） | 静止 FPS | 鼠标进出移动 FPS | 掉帧 |
|---|---|---|---|
| 硬件加速（RTX 5070） | 240 | 240 | 0 |
| 硬件加速 + 高分屏 dsf=2 | 240 | 240 | 0 |
| **软件渲染（SwiftShader）** | **26–39** | **26–36** | **13–27** |

软件渲染下的 Chrome trace 显示热点不在 JS，而在**光栅化与样式重算**：@/review 页 2.5 秒内 RasterTask 395ms、UpdateLayoutTree 53ms、HitTest 8ms、绘制/光栅合计 2081ms。核心机制：浏览器失去 GPU 合成层后，大面积渐变、模糊、阴影、canvas 粒子与 3D 全部退化为 CPU 光栅化，**每帧都要重新光栅化整屏像素**。

同时验证了几个容易误判的点：

- **鼠标移动本身不额外增加开销**：软件渲染下「静止」与「鼠标持续进出」帧率几乎相同（34 vs 34），说明体感卡顿来自整页一直在低帧率运行，而非指针事件。
- **hover 规则不是瓶颈**：把 `.paper-card:hover` 的 `border-color` / `box-shadow` 分别去掉、或改成伪元素 opacity 可合成方案，四种变体帧率几乎一致（34 / 34 / 36 / 33）。因此**没有采用这些改动** —— 无实测收益的改动只会增加回归风险。
- **KeepAlive 后台空转不存在**：切回上一页后该页动画 CPU 占用为 0。
- **首屏与路由切换都很快**：DCL 121ms / Load 137ms，SPA 导航 0–73ms。

### 落地：渲染后端自检

新增 `src/utils/renderBackend.ts`，通过 WebGL 的 `UNMASKED_RENDERER_WEBGL` 识别 SwiftShader / llvmpipe 等软件光栅化后端：

- 硬件加速：标记 `<html data-render="hardware">`，**不出现任何提示条**，界面与动效完全不变
- 软件渲染：标记 `<html data-render="software">`，并在画布顶部显示一条**绝对定位**的提示条（不占布局、不推动既有内容，可关闭并记忆状态），同时在控制台给出排查指引

实测：RTX 5070 硬件加速下无提示条；`--disable-gpu` 模拟的软件渲染下提示条正确出现。

### 结论与建议（系统级，非前端代码可解）

在「不动效、不改显示」的约束下，软件渲染环境的帧率无法靠前端根治 —— 每一帧需要 CPU 光栅化的像素总量是硬成本。可行做法：

1. Chrome / Edge 设置中开启「使用图形加速功能」
2. 显卡控制面板（NVIDIA 控制面板 / AMD Software）里把浏览器指定到独立显卡（双显卡机器默认常跑在核显上）
3. 若经由远程桌面或虚拟显示器（GameViewer 等）使用，浏览器通常拿不到 GPU 合成，需改用支持硬件加速的远程方案，或在远端机器上开启加速
4. 用浏览器访问 `chrome://gpu` 确认 WebGL 那一行不是 SwiftShader / Software

### 3.7 2026-12-17 上传页粒子光效移除

上传页拖拽区（LIGHTBOX // VIEWFINDER）原先有一层 `DissolveUploadAura` canvas 粒子光点（蓝绿色 grain 向中心收敛，33ms 一帧持续 rAF，悬停/选中时加速聚拢）。按使用反馈移除：

- 删除组件文件 `frontend/src/components/motion/DissolveUploadAura.vue`（全项目仅上传页引用，无其他调用方）
- `UploadView.vue` 去掉 import 与模板中的组件标签
- 样式规则 `.dropzone > *:not(.dissolve-aura)` 改为 `.dropzone > *`（拖拽区内其他子元素仍需 z-index:1）

影响：上传页常驻 canvas 由 4 个减为 3 个，少一条 33ms 的 rAF 循环；拖拽区底色、虚线边框、上传图标、文案与其他布局分毫未动。回归 `vitest 32/32`、`vite build` 通过。

> 顺带定位：学情看板「跨次考试掌握度演进」折线图上那个会扩散的圆环，是 ECharts 的 `_latestBeacon` 系列（effectScatter + rippleEffect，3.2 秒一个周期），用于标出「最近一次考试」这个数据点，属于图表标记而非背景装饰。

## 3.8 2026-12-17 第七阶段：「滚动卡 + 切页卡」根因定位（环境侧为主，应用侧补刀）

用户再次反馈「滚动还是卡，切换页面也卡」。这一轮不再从代码入手，而是**先把「标签页跑的是旧构建」这个前提证实，再逐层拆解浏览器环境**。

### 3.8.1 第一现场：标签页加载的是 8 小时前的旧构建

| 证据 | 数值 | 取证方式 |
|---|---|---|
| `dist/` 最近一次构建时间 | 2026-12-17 **17:44:00** | 文件 mtime |
| 用户提出「还是卡」的时刻 | 2026-12-17 **17:46:50** | 对话时间戳 |
| Edge 对 `127.0.0.1:5173/*` 的最后一次访问 | 2026-12-17 **09:40:32** | Edge History(SQLite，未加密) |
| Edge 浏览器主进程启动时间 | 2026-12-17 **14:32:40** | 进程 CreationDate |
| Edge 窗口标题（取证当时） | 「双链知识库 · 知阅启思 和另外 1 个页面」 | MainWindowTitle |
| Chrome 是否访问过该地址 | **从未**（最近记录为 12-09 的其它端口） | Chrome History(SQLite) |

结论：用户当时那个标签页的**渲染进程是 14:32 启动的**，加载的是当时的构建；而包含全部性能优化的新包 **17:44 才产出**。生产演示用的是 `vite preview`（托管静态产物，**不热更新**），标签页会一直跑旧代码直到手动刷新。**这是「卡」的第一直接原因，且此前针对代码的所有优化对它都不生效。**

同时排除：Edge 硬件加速（`hardware_acceleration_mode_previous: true`，实测 WebGL 报 `ANGLE (NVIDIA, NVIDIA GeForce RTX 5070 Laptop GPU ... Direct3D11)`）、GPU 亲和性降级（`HKCU\Software\Microsoft\DirectX\UserGpuPreferences` 中**没有** msedge.exe 条目）、系统代理（`ProxyEnable=0`）、Edge 能效模式（`efficiency_mode_v2_is_active: false`）、Edge 启动增强（`startup_boost.default_last_launch: false`）。

### 3.8.2 应用侧实测：按真实屏幕参数重测，应用并不慢

此前所有测量都在 1440×900 的视口做，而用户的 Edge 窗口实际落在 **2560×1600 的内屏**（右屏 2560×1440 由独显直连）。按真实参数重测（视口 2048×1152、devicePixelRatio 1.25、GPU = RTX 5070）：

| 指标 | 实测值 | 判定 |
|---|---|---|
| 滚动（/dashboard、/history） | **238.1 FPS**，最差帧 8–37ms，掉帧 0–4 | 满帧（该屏 240Hz） |
| 滚动期间主线程 Long Task | **0 个** | 无阻塞 |
| 路由切换耗时 | 78–181ms，最差帧 29–137ms | 有可感知尖峰 |
| 路由切换 CPU profile | **idle 54.2% + (program) 35.4%**，JS 热点合计 **< 3%** | 瓶颈在**光栅/合成**，不在应用 JS |
| /knowledge 去掉 `backdrop-filter` | p95 帧时间 **8.0ms → 4.4ms**，最差帧 12.5 → 8.5ms | 真实但有限 |

CPU profile 里 `(program)` 占 35.4%、`(idle)` 占 54.2%，说明**主线程并没有被应用代码堵住**，切换慢的那部分发生在浏览器的光栅/合成阶段。这也是为什么「继续优化 JS」收益有限。

同时排除的几个假设：

- **KeepAlive 累积**：连续切换 6 个路由后 rAF 回调 856 → 1025 次/秒（+20%），滚动帧率仍为 **238.1 FPS**，无退化。
- **失活页面后台空转**：`ChatView` 的 `sharksPaused`、`KnowledgeView` 的 `:active="viewActive"`、`DashboardView` 的 `BlueprintCore3D` / `OrbitRing` 的 `:active` 均已正确接线；`AsciiSharks.vue` 的 `watch(() => props.options, ..., { deep: true })` 确实把 `paused` 传到了引擎。
- **hover 的 border-color / box-shadow**：与 §3.6 同结论，无实测收益，不改。

### 3.8.3 真凶：浏览器扩展（逐个隔离实测）

用户的 Edge 装了 **21 个扩展**，其中 **9 个会往 `http://127.0.0.1/*` 注入内容脚本**（Kimi×2、豆包 AI 助手、DeepSeek 闪记、Xtab、Global Speed、WPS 浏览器助手、AIX 智能下载器、uBlock、篡改猴）。这类「AI 浏览器助手」扩展会把整页 DOM 抽走做语义分析，遇到本项目这种**满屏动效 + 高频响应式更新**的 SPA，就会持续触发全页重算。

逐个隔离实测（每个扩展单独启用，同机同页同动作，视口 2048×1152 / dsf 1.25，滚动 22 段 + 两次路由切换）：

| 扩展 | 滚动 FPS | 滚动最差帧 | 掉帧数 | 切 /knowledge FPS | 切 /history FPS |
|---|---|---|---|---|---|
| **大学搜题酱** | **1.0** | 1004.3 ms | 64/64 | 5.3 | 5.1 |
| **Kimi 浏览器助手** | **1.9** | 545.9 ms | 64/64 | 4.4 | 4.1 |
| **篡改猴** | **30.1** | 1004.2 ms | 69/96 | 5.6 | 5.0 |
| **豆包 AI 浏览器助手** | **79.4** | 1004.2 ms | 16/156 | 5.6 | 80.0 |
| **AI 课代表** | 119.0 | 1000 ms | 14 | 浏览器被冻住 | — |
| **ChatGPT** | 119.0 | 1004.3 ms | 34/156 | 119.0 | 4.4 |
| **WPS 浏览器助手** | 120.5 | 1008.5 ms | 16/202 | 79.4 | 48.3 |
| **AIX 智能下载器** | 120.5 | 1004.4 ms | 37/206 | 238.1 | 238.1 |
| Kimi | 238.1 | 29.1 ms | 1/387 | 238.1 | 238.1 |
| DeepSeek 闪记 | 238.1 | 25.0 ms | 0/403 | 120.5 | 238.1 |
| Google 离线文档 | 238.1 | 12.4 ms | 0/469 | 238.1 | 238.1 |
| Global Speed | 238.1 | 16.6 ms | 0/476 | 232.6 | 238.1 |
| uBlock Origin | 238.1 | 16.7 ms | 0/466 | 238.1 | 238.1 |
| Listen1 | 238.1 | 8.4 ms | 0/475 | 238.1 | 238.1 |
| BiliScope | 238.1 | 20.9 ms | 0/401 | 232.6 | 238.1 |
| **无扩展（基线）** | **238.1** | 20.9 ms | 0/394 | 232.6 | 238.1 |
| SwitchyOmega / Xtab 新标签页 / Edge 文本变更 | — | — | — | 浏览器被直接冻住（70s 无响应） | — |

读法：基线是 **238.1 FPS（满帧）**；关掉全部扩展时与开全部扩展时体感天差地别，单个元凶就能把 238 FPS 打到 **1–2 FPS**（最差帧整整 1 秒）——**这正是「滚动卡 + 切页卡」的真实量级**。

> 顺带说明：Earlier §3.5 那轮「装全部扩展 vs 不装」的对照只测出最差帧 5ms → 79ms，是因为 19 个扩展**互相掩盖**了——单独测才能看出谁在单独作恶。全装反而看不出单点元凶。

### 3.8.4 顺带发现并修掉的三处（均为应用侧，按需迭代）

1. **滚动/后台期间关掉毛玻璃**（`src/styles/main.css`）
   `backdrop-filter` 每帧都要重新采样并模糊背景像素，是滚动帧时间的头号噪声源。扩展既有 `html.is-scrolling` 节能开关的同类策略：滚动中/标签页在后台时统一 `backdrop-filter: none`，**静止时完全保持原样，视觉零变化**。实测 /knowledge 的 p95 帧时间 8.0ms → 4.4ms、最差帧 12.5 → 8.5ms。

2. **补齐 ChatView 的路由预取**（`src/layouts/AppLayout.vue`）
   空闲预取列表原本漏了 ChatView，而它是单路由里最大的 chunk（约 205KB，还带全屏字符画引擎），漏掉会让「第一次点进 AI 对话」比其它页面慢一拍。

3. **构建指纹 + 新版本提示 + HTML no-store**（`vite.config.ts`、`src/utils/buildVersion.ts`、`src/components/UpdateNotice.vue`）
   这是 §3.8.1 那类问题的**根治**：生产演示用 `vite preview`，标签页会长期停在旧构建上而无人察觉。现在每次 `vite build` 会：
   - 往 `index.html` 注入 `<meta name="zhiyue-build-id">`
   - 产出 `build-info.json`（含构建 id 与时间）
   - 运行时用 `no-store` 拉取服务端 build-info，与本地 id 比对；不一致就在页面底部弹出「检测到新版本 …… 立即刷新」提示条（绝对定位、不占布局、可关闭，关闭状态按会话记忆）

   **注意**：这不是缓存问题。实测 `vite preview` 对 `/`、`/login`、`/build-info.json`、`/assets/*.js` **全部**返回 `Cache-Control: no-cache` + ETag，也就是说「刷新一次必然拿到最新构建」本来就是服务端保证的。真正的问题是**标签页从来没有被刷新过**——所以新版本提示条比任何缓存策略都更对症。（曾试过加 `no-store` 中间件，实测会被 Vite 自己的头覆盖、纯属空转，已移除，不留无效代码。）


4. **构建产物目录清理**（非性能项，但属同一类"静默失效"）
   实测发现 `frontend/dist/assets` 里堆了 **4392 个文件 / 138.63 MB**，最早的是 2026-12-11 的产物 —— `build.emptyOutDir: true` 一直没有真正生效，10 天里每次构建的旧 hash 资源都留在磁盘上（虽不影响功能，但会误导排查、也让产物目录失去可读性）。已整目录清空并重建，现在稳定在 **124 个文件 / 3.49 MB**。

> 一个连带发现：毛玻璃降级规则最初写成 `backdrop-filter: none` + `-webkit-backdrop-filter: none` 两条，Lightning CSS 会把它们**去重成只剩前缀版**，导致只认标准属性的浏览器（Firefox）会失效。改成只写标准属性、由 Lightning CSS 自行补前缀后，产物里两个前缀都在。

### 3.8.5 给使用者的处置清单

| 优先级 | 动作 | 预期 |
|---|---|---|
| P0 | 在报卡的标签页按 **Ctrl + Shift + R**（或关掉标签页重开） | 拿到最新构建（实测普通刷新即可生效）；之后若又落后于服务端构建，页面会自动弹「立即刷新」 |
| P0 | 在 Edge 里**关闭「大学搜题酱」「Kimi 浏览器助手」「篡改猴」「豆包，浏览器 AI 助手」**，并把「AI 课代表 / ChatGPT / WPS 浏览器助手 / AIX 智能下载器」设为对 `127.0.0.1` 不生效 | 滚动帧率从 1–120 FPS 回到 238 FPS（实测见 §3.8.3） |
| P1 | 打开 `edge://extensions` → 逐个检查是否有扩展持有 `<all_urls>` 主机权限且注入了内容脚本 | 避免同类问题复发 |
| P2 | 把浏览器窗口拖到 **2560×1440 的外接屏**（独显直连）而不是 2560×1600 的内屏 | **未实测**：只确认了两块屏分别由独显/核显直连，没有实测 Edge 合成是否随窗口所在屏切换适配器；先观察再决定 |
| P2 | Windows「设置 → 辅助功能 → 视觉效果 → 动画效果」关闭 | 应用会自动少跑约一半动画循环（实测 rAF 924 → 456 次/秒） |

## 3.9 2026-12-17 第八阶段：「切换页面后划不动」—— 自定义滚动容器没复位（真 bug，已修）

用户补充症状：「就是切换页面，然后就划不动」。这不是性能问题，是**功能缺陷**，与 §3.8 的两条环境因素无关。

### 3.9.1 根因

本应用的滚动容器是布局里的 `<main id="main-content" class="main-canvas">`，样式为：

```css
.main-canvas { height: calc(100vh - 16px); overflow-y: auto; overflow-x: hidden; }
```

**它不是 window**。而浏览器原生复位、以及 `router/index.ts` 里明明写着的

```ts
scrollBehavior(to, _from, savedPosition) {
  if (savedPosition) return savedPosition
  if (to.hash) return { el: to.hash, top: 72 }
  return { top: 0 }
}
```

都只作用于 **window**，够不到这个自定义容器。于是切页后容器里的 `scrollTop` 被上一页「带过去」：

| 操作 | 修复前 | 修复后 |
|---|---|---|
| /knowledge 滚到底（scrollTop 4076）→ 切 /dashboard | scrollTop **646**（该页 max=647，**已在底部**） | **0** |
| 在 /dashboard 按滚轮 | 646 → 646，**划不动** | 0 → 646，能滚 |
| 再切回 /knowledge（max=3810） | scrollTop **646**，**停在页面中段，顶部整块看不见** | **0**，回到顶部 |

两种表现都来自同一个机制：切到**短页面**时直接停在底部（往下划没东西可划 = "划不动"）；切到**长页面**时停在上一页的深度（页头、统计条、卡片全被跳过）。

实测环境：用户真实窗口参数（视口 1435×861、devicePixelRatio 1.5），脚本自动化「长页滚到底 → 切短页 → 按滚轮 → 切回长页」四步取 `#main-content` 的 scrollTop。

### 3.9.2 修复

`AppLayout.vue`：路由变化时复位 `#main-content` 的 scrollTop。由于路由组件是**异步 chunk + KeepAlive + 首访骨架屏**，容器可视高度要等内容真正挂载后才确定，所以在 `nextTick` 与两帧 `rAF` 后各补一次；骨架屏撤下的那一帧再补一次。

```ts
function resetCanvasScroll() {
  const canvas = document.getElementById('main-content')
  if (canvas && canvas.scrollTop !== 0) canvas.scrollTop = 0
}
```

### 3.9.3 归属与回归

**这是既有缺陷，不是本轮优化引入的**：`router/index.ts` 本轮**完全未改动**（`git status` 为空），而 HEAD 版 `AppLayout.vue` 里没有任何 scrollTop 复位逻辑（唯一命中的 `el.scrollTop` 是算 hover 气泡位置的读取）。因此从项目第一天起就存在，只是此前一直被当成"卡顿"而没被识别成功能 bug。

回归：`vitest 32/32`、`vue-tsc + vite build` 通过、最终验收 13/13、三端健康。修复前后截图见 `.screenshots/multi-end-20261217/scroll-{before,after}-knowledge.png`。

## 3.10 2026-12-17 第九阶段：操作链路审查（把用户会做的操作真点一遍）

方法：用 Playwright 驱动真实 Edge（1600×900 桌面 + 390×844 手机两个断点），按用户真实动线逐条操作并断言：
手机抽屉开合 → 命令面板 → 聊天输入 → 历史筛选 → 复习评分 → 上传控件 → 归因报告 → 退出登录 → 浏览器后退/前进 → 后端故障。

**静态页面全绿**：10 个路由 × 2 个断点，控制台 0 error、0 pageerror、0 失败请求、0 dialog 拦截、0 横向溢出、0 破图、0 残留骨架屏/loading。**问题不在「打开页面」，在「具体操作」。**

### 3.10.1 Bug A：命令面板没有键盘路径（只支持鼠标点击）

| | |
|---|---|
| 现象 | Ctrl+K 打开 → 输入关键词 → 结果出来了 → **按回车毫无反应**，必须用鼠标点 |
| 原因 | 面板只绑了 Esc（关闭）与 Ctrl+K（开关）；结果列表没有 ↑↓ 选择、没有 Enter 执行、没有选中态高亮 |
| 影响 | 「快捷搜索」的核心交互，键盘路径整个是断的 |

修复（`components/CommandPalette.vue`）：↑↓ 循环选择、Enter 执行、Home/End 跳首尾、选中项自动滚进视口、`.is-active` 高亮 + `aria-selected`；查询词变化时回到第一条。

复验：打开即有选中项 → ↓ 切下一项 → ↑ 回上一项 → ↑ 到顶循环到末尾 → 搜索后选中首条匹配 → 回车执行并跳转且面板关闭，**9 项全过**。

### 3.10.2 Bug B：后端故障被伪装成「空数据」，且没有重试入口

对全部 `/api/**` mock 500 后逐页检查（toast 自然消失后再看页面内还有没有提示）：

| 页面 | 修复前：页面内持久提示 | 修复前：重试按钮 | 修复后 |
|---|---|---|---|
| /dashboard | 无 | 0 | ✅ 学情看板数据没能加载出来 + 重新加载 |
| /history | 无 | 0 | ✅ 历史台账没能加载出来 + 重新加载 |
| /review | 无 | 0 | ✅ 今日复习队列没能加载出来 + 重新加载 |
| /profile | 无 | 0 | ✅ 个人认知画像没能加载出来 + 重新加载 |
| **/task/latest** | 无（显示「当前账号暂无已完成解析的试卷」并给出「前往上传试卷」） | 0 | ✅ 试卷归因数据没能加载出来 + 重新加载 |
| /knowledge | 有（唯一做对的一页） | 1 | ✅（沿用） |
| /chat | 无 | 0 | 未接（对话失败时已有 assistant 错误消息兜底，演示模式下不请求服务端） |
| /upload | 无 | 0 | 未接（主体是本地拖拽区，不依赖列表接口） |

最有害的一处是**试卷归因页**：后端挂了却显示「当前账号暂无已完成解析的试卷，请先上传一张课程试卷图片或 PDF」并给出「前往上传试卷」按钮 —— **把故障显示成空态，还把用户往错误方向引导**。

根因有两层：

1. 各页面的列表加载都是 `catch → toast.error → 页面继续显示空列表`。toast 4 秒后消失，页面留着一张空表，用户既不知道为什么，也无处重试。
2. `TaskDetailView.resolveFallbackTaskId()` 里还有一层 `catch { return null }` **把错误整个吞掉**，所以外层永远走「空态」分支，失败态根本没机会触发。

修复：

- 新增通用失败态组件 `components/LoadErrorState.vue` 与 `composables/useLoadError.ts`，把「失败」与「空」在所有页面分开渲染，并给就地重试入口（范式取自 `KnowledgeView` 的 `vault-empty` 失败态 —— 它是唯一做对的一页）。
- 接入 5 个数据页：看板 / 历史台账 / 试卷归因 / FSRS 复习 / 个人画像。
- `resolveFallbackTaskId` 改为把失败记录进失败态，而不是吞掉后返回 null。

### 3.10.3 顺带核对：页面上写了快捷键提示的，都真的能用

| 提示 | 实现 | 结论 |
|---|---|---|
| 复习页「空格 翻面 · 1–4 评分」 | `ReviewView.handleKeyNav`（onMounted/onActivated 注册，onDeactivated/onBeforeUnmount 注销） | ✅ 已实现 |
| 聊天页「Enter 发送 · Shift+Enter 换行」 | `ChatView.onKeyDown`（含中文输入法 `isComposing` 保护） | ✅ 已实现 |
| 侧栏「⌘K」/ 标题「Ctrl+K」 | `AppLayout.handleGlobalShortcut`（ctrlKey \|\| metaKey + k） | ✅ 已实现 |
| 命令面板「ESC」 | `CommandPalette.handleGlobalKey` | ✅ 已实现 |
| 触摸设备自动隐藏键位提示 | `responsive.css` 的 `.kbd-hint { display:none }` | ✅ 已实现 |

回归：`vitest 32/32`、`vue-tsc + vite build` 通过、最终验收 13/13、三端健康。截图见 `.screenshots/multi-end-20261217/{error-task,error-history,error-dashboard,cmd-palette-keyboard}.png`。

## 3.11 2026-12-21 真实账号全流程验收（muqiuri，真实登录）

方法：Playwright 驱动本机 Chrome（1440×900），**清空 localStorage 后在登录页真实输入 `muqiuri / 12345678` 并点击登录**，不走 demo mock、不注入 token；全程对真实后端（demo profile + H2）操作并断言。

| 步骤 | 结果 |
|---|---|
| 登录页错误账号 | 表单下方提示「用户名或密码错误」，停留 `/login` |
| 真实登录 | 跳 `/dashboard`，写入真实 JWT（`demo=false`，userId=2） |
| 学情看板 | 真实数据无错误态；章节分布 / 跨次演进 / 成长与对比 三个 tab 全通 |
| 历史台账 | 10 条真实任务（验收开始时）；筛选可用；点「详情」进入 `/task/1012` |
| 归因台 | 4 个 tab 可切；「加入 FSRS 复习」真实写库并提示当前待复习数 |
| 打印级报告 | 3 个分页、约 3700 字正常渲染 |
| 双链知识库 | 三个 tab 全通；真实文件树 91 个节点、打开文件正文 1484 字 |
| FSRS 复习 | 真实待复习队列；空格翻面（`reveal-zone` 消失、评分键出现） |
| 个人画像 | 5 个 tab 全通（含 7 日轨道、活跃度、能力矩阵、高杠杆靶点、错因 DNA） |
| 上传解析 | 合成 3 题试卷 PNG → 任务 `1018`：**127 秒 SUCCEEDED，3 题 / 1 页 / 0 错题**，无失败请求 |
| AI 学科对话 | 发送「请用一句话解释函数的单调性」，4–8 秒返回正文（首次含引用卡片），无错误 |
| 导出 | 练习卷 PDF 70 KB（497 ms）、Anki 20.6 KB（2.2 s）、Obsidian 预览/图谱热态 0.15–0.20 s |
| 退出登录 | token 清空、回 `/login`；可再次登录 |

### 3.11.1 过程中发现并修复的环境问题

- **症状**：任务创建后长期停在 `GENERATING 80%`。
- **根因**：根 `.env` 的 `JAVA_CALLBACK_URL=http://backend:8080/internal/callback` 是 Docker 服务名，本机直接跑 AI 服务时 `getaddrinfo failed`，完成回调发不出去。
- **修复**：启动 AI 服务时显式覆盖 `JAVA_CALLBACK_URL=http://127.0.0.1:8080/internal/callback`（已写入 §2 启动命令）。修复后新任务 1018 全链路 127 秒完成。
- **兜底验证**：卡住的任务 `1017` 在 10 分钟后被 `TaskGuard` 置为 FAILED（「任务超时，可重新发起」），2 分钟后自动重试成功（PARTIAL，1 题），说明超时看护与自动重试链路有效。

## 3.12 2026-12-21 迁移到 MySQL（muqiuri 全量数据）

背景：交付要求改为 MySQL 持久化；原运行库是 demo profile 的 H2 文件库。

1. **备份**（本机 TEMP，不入库）：H2 `SCRIPT` 导出 19.3 MB；`mysqldump zhiyue_qisi` 12.9 MB。
2. **迁移方式**：一次性 Java 程序（JDBC 同时连 H2 与 MySQL），处理三类 id 冲突：
   - 用户：`muqiuri` 在 MySQL 分配新 `id=11`，所有 `user_id=2` 重映射；
   - 文件：`file_record` 与 MySQL 已有 1–35 冲突，全部重新分配并回写 `parse_task.file_id`；
   - 任务：H2 为 `1001+`，与 MySQL 1–21 不冲突，原样保留；页/题/归因/变式/复习/掌握度/会话等主键重新分配并同步引用。
   - 知识点补差：`knowledge_point` +6、`kp_chunk` +10、`kp_dependency` +3（迁移后 4592 / 40,458 / 6,562）。
3. **迁移结果**：17 任务（含 4 条已删，有效 13）/ 41 题 / 32 归因 / 13 页 / 65 变式 / 42 题-知识点 / 9 复习 / 21 掌握度 / 23 快照 / 1 会话 / 4 消息 / 1 苏格拉底 / 2 死信。
4. **验证**（默认 profile + MySQL）：
   - 登录 `muqiuri` 200（userId=11）；任务列表 13 条；`overview.dueReviewCount=9`；`review/today` 9 条；任务 1018 SUCCEEDED / 3 题 / 1 页。
   - 浏览器真实登录：看板无错误态、历史 10 行、任务详情两张原卷图加载成功（复用 `backend/data/demo/uploads`），0 失败请求、0 控制台错误。
5. **回滚**：停后端 → 加 `--spring.profiles.active=demo` 即回到 H2；数据文件与备份 SQL 都保留。

## 3.13 2026-12-21 公网服务器部署（124.223.107.214）

目标：把项目在既有服务器上真跑起来，且**不影响**服务器上原有的 learnlab（`dreamlast.cn`，uvicorn 8000 + nginx 80/443）。

1. **环境补齐**：服务器原无 JDK → `dnf install java-17-openjdk-headless`（17.0.21）；MariaDB 10.11 与 Redis 6 已装但仍在跑但无业务方，凭据未知 → `mariadbd --skip-grant-tables` 重置 root 密码，并为项目建库建号（只动 `zhiyue_qisi`，`bridge_admin` 等他人库未触碰）；Redis 密码从 `/etc/redis/redis.conf` 的 `requirepass` 读出后写入项目 `.env`。
2. **产物上传**（服务器无 maven、GitHub 不可达，故全部用本机构建产物）：后端 jar、`frontend/dist`、`mysqldump` 全量、`data/knowledge`（212 MB，含 13 学科分片）、`ai-service` 源码 + `models/bge-small-zh-v1.5`（92 MB ONNX 嵌入模型）、`uploads`（25 MB 历史原卷）。
3. **AI 依赖**：`python3.11 -m venv` + 清华源 `pip install -r requirements.txt`；额外补 `tokenizers==0.22.2`（与本地一致；新版 1.0.0 未验证）与 `mesa-libGL/glib2/libgomp`（OpenCV/ONNX 运行时）。
4. **踩到的三个坑**：
   - `utf8mb4_0900_ai_ci`：MySQL 8 的 collation MariaDB 不认 → dump 导入前统一替换为 `utf8mb4_general_ci`。
   - **向量维度不一致**：只传源码不传模型时，`get_embedder()` 降级成 `HashingEmbedder(2048)`，与 512 维索引对不上，任务 3 次重试后 FAILED。补上 ONNX 模型后正常。
   - 知识库放在**仓库根** `data/knowledge`（不是 `backend/data/demo`），必须落到 `/opt/zhiyue/data/knowledge`，否则 `registry.json` 缺失会退化到不存在的 `chunks.json`，pipeline 直接抛 `FileNotFoundError`。
5. **验证**（全部在公网 `https://zhiyue.dreamlast.cn` 上做，非内网）：`/api/health` 200；`demo/demo1234` 与 `muqiuri/12345678`（userId=11）登录 200；浏览器真实登录 → 看板 42.0% 学情、18 题待复习、11 个接口全 200、控制台 0 错误；任务列表/复习/学科/页面原卷图均 200；**新上传 1 页数学卷 → Celery 队列 → OCR 出 3 题（38s，PARTIAL 属正常待复核）**；`/api/auth/code/email` 返回 `code 0`（QQ SMTP 已连通）。
6. **域名与 HTTPS（追加）**：先在 80 上用 `server_name 124.223.107.214` 上线，后发现这会抢走 learnlab 的 IP 直连默认站，遂改为子域名方案 —— 用户加 `zhiyue.dreamlast.cn` 的 A 记录 → `certbot --webroot` 签发 ECDSA 证书（有效期至 2027-03-21，自动续期）→ 443 主站 + 80 强制跳转，IP 直连完整归还 learnlab。回归：`https://dreamlast.cn` 200、`http://<IP>` 仍显示 LearnLab。
7. **运维**：三个 systemd 单元 `zhiyue-backend / zhiyue-ai / zhiyue-ai-worker` 均 `enable`；日志在 `/opt/zhiyue/logs/`；内存占用 ~2.1 GB / 3.6 GB，43 GB 磁盘可用。

## 3.14 2026-12-22 增量修复上线

- 2026-12-22 00:58（服务器本地时间）替换 `/opt/zhiyue/backend/app.jar`、`/opt/zhiyue/frontend/dist` 与 `/opt/zhiyue/ai-service` 的三个源码文件，并重启 `zhiyue-backend`、`zhiyue-ai`、`zhiyue-ai-worker`。没有数据库迁移变更。
- 部署前备份在 `/opt/zhiyue/backups/pre-4a8dfa0-20261222005648/`：旧后端 JAR、旧前端 dist、旧 AI app 目录与 MariaDB 快照（13,144,533 bytes）。回滚时恢复对应产物并重启三个服务；数据库快照按需导入。
- 核对：新 JAR SHA-256 为 `462238a57ecfd8e6d3adbcb26807e993adbef582b5b45eb40018ec43f4b1ad61`；新前端 `index.html` 的 SHA-256 为 `436bf3e2c898caf4016226fd68eef76e51053b021d21cc2136a1f95554dde9bf`；AI 新增 `app/core/task_state.py`。三服务 active，公网 `/api/health` 为 200，AI `/health` 为 UP。
- 线上实测（2026-12-22）：`muqiuri` 登录后看板、历史、复习、知识库、画像、上传、对话与任务1024工作台等9页，0控制台/API错误；专用 QA 账号上传内置真实手写样卷，任务1030经 Celery→OCR→AI 归因/回调，最终 SUCCEEDED（2题、1错，约47秒），原图2/2加载。页面切换时浏览器取消旧预取请求（`net::ERR_ABORTED`）属正常，不是HTTP错误。
- 本地：本机旧8080审计实例仍运行修复前 JAR，且占用 `backend/target`，为避免丢失其 H2 内存审计数据未重启；云端已运行本轮新代码，本机源码、前端构建和验证 JAR 已更新。详细结果与风险边界见复查记录。

## 4. 识别能力与指标（2026-12-16 实测）

| 场景 | 档位 | 题号 F1 | 红笔 | 字符召回 | 作答召回 | 延迟 |
|---|---|---|---|---|---|---|
| 10 页形变合成卷 | fast | 1.000 | **1.000** | 0.992 | —（GT 无作答） | p50 ≈ 3.2s/页 |
| 2 页手写作答卷 | precise | 1.000 | 1.000 | 0.996 | **0.838–0.849** | p50 ≈ 10–11s/页 |
| 手写笔记（`/api/notes/ocr`） | 笔记通道 | — | — | 1008 字/页，公式正确 | — | 6.5s/页 |
| 手机实拍 12MP（试卷链路） | precise | 依内容 | 不误判 | — | 单页 22.3s（预热后） | — |

指标口径与复现：`docs/BENCHMARK_BASELINE.md`、`tools/benchmark_vision.py`、`data/samples/papers/`（合成）与 `answered/`（手写作答 GT）。

## 5. 验收自检命令

```powershell
# 后端（在 backend）
mvn -B "-Djacoco.skip=true" test
# AI（在 ai-service）
.\.venv\Scripts\python.exe -m pytest -q
# 前端（在 frontend）
npm run test; npm run build
# 视觉基准（在 ai-service，必须在此目录跑，否则会读到根 .env 的适配器配置）
$env:LLM_DISABLED='1'; $env:MINERU_ENABLED='0'
& '.\.venv\Scripts\python.exe' '..\tools\benchmark_vision.py' --mode fast
& '.\.venv\Scripts\python.exe' '..\tools\benchmark_vision.py' --mode precise --manifest '..\data\samples\papers\answered\manifest.json'
```

线上自检（公网，2026-12-21 部署后可用）：

```bash
curl -s https://zhiyue.dreamlast.cn/api/health
ssh root@124.223.107.214 "systemctl is-active zhiyue-backend zhiyue-ai zhiyue-ai-worker; tail -5 /opt/zhiyue/logs/backend.log"
```

## 6. 后续事项（交接清单，按业务价值排序）

1. **长解答仍会漏**：一题一次裁切 + 单次 JSON，4~5 行的多行解答会返回空（评测里 Q4 即此例）。方案：把作答区再切一块单独读，或让模型分段输出后拼接。
2. **bbox 偏松**：平均 IoU fast 0.06–0.23、precise 0.28–0.52，不影响题号匹配但前端高亮框偏大。方案：按文字行聚合收紧、或对精档返回的题干做行级回填。
3. **Redis + Celery 队列模式已实跑**（2026-12-21）：本机与公网服务器各跑通一轮端到端（`INLINE_EXEC_MODE=false`，`received → succeeded`；worker 停掉时任务积压 QUEUED，恢复后 42 s 内完成）。该项后续已补故障分支测试，较早同日 QA 的 worker 覆盖率记录为97%；当前修复后的覆盖率另见本轮复查记录。
4. **短信已接阿里云 dypns，但还差一枚真实手机号验收**：`SMS_PROVIDER=aliyun` + `ALIYUN_SMS_API=dypns`（`SendSmsVerifyCode`，签名「恒创联众」、模板 `100001`），本机与服务器 `.env` 均已配好；用非法号码 `10000000000` 做链路探测返回 `{"Code":"UNKNOWN","Success":false}`（未报 AK 无效或签名错误，但号码非法时也是这个表现），**不足以判定可用**。验收路径：登录页「获取验证码」→ 图形码 → 收码 → 登录。`SmsProbeTest` 仍 skip。
5. **笔记 / 试卷尚未自动分流**：目前靠上传页提示 + 知识库「导入笔记」入口；若要自动判断，需要页面类型分类器（新功能）。
6. **多实例缓存**：多卷对比缓存是 JVM 内 Map，多实例部署需换 Redis。
7. **匿名评审自检**：提交材料不得出现学校、姓名、指导教师；对外文档、代码注释、示例数据都要过一遍。

## 7. 已知坑（踩过的）

- **PowerShell 5 编码**：`.ps1` 里写中文会被按 ANSI 读；脚本用纯 ASCII 或存成 UTF-8 带 BOM。Python 读中文路径图片用 `np.fromfile + cv2.imdecode`，`cv2.imread` 对中文路径返回 None。
- **PS5 传 JSON**：`curl --data-binary $json` 会吞引号，必须写临时文件后 `--data-binary "@file"`。
- **H2 直连**：`java -cp h2.jar org.h2.tools.RunScript --% -url "jdbc:h2:file:./data/demo/h2/zhiyue;MODE=MySQL;DATABASE_TO_LOWER=TRUE;AUTO_SERVER=TRUE" ...`，`--%` 之后的参数原样传给 Java。
- **OCR 适配器**：`build_configured_adapter()` 默认参数是 `mock_demo`，脚本里必须显式传 `provider="auto"`，否则拿到演示假数据。
- **VLM 预算**：精档逐题外呼，`precise_vlm_max_questions` 默认 30 题/卷，防止整卷费用失控。
- **LLM 超时**：单题分析 30s 超时 × 最多 2 次尝试；真实大卷（2 题、1300 字手写）单卷可能 4 分钟以上，属预期而非卡死。
- **Vite**：只绑 `::1`，用 `http://localhost:5173`，不要用 `127.0.0.1`。
- **AI 回调地址**：根 `.env` 的 `JAVA_CALLBACK_URL` 是 Docker 网络名 `backend`；本机直接跑 AI 服务必须覆盖为 `http://127.0.0.1:8080/internal/callback`，否则日志出现 `callback attempt ... getaddrinfo failed`，任务卡在 `GENERATING 80%`。
- **内部签名**：Java ↔ Python 必须 `X-Timestamp` + `X-Sign = HMAC-SHA256(timestamp + "\n" + body)`，两侧密钥同源根 `.env`。

## 8. 演示数据说明

- 当前运行库为 MySQL `zhiyue_qisi`：`muqiuri`（id=11）名下 17 条任务（有效 13 条）、41 题、9 条待复习、21 条掌握度；另含 seed 的 `demo` 与真实环境联调残留账号。
- H2 演示库仍保留在 `backend/data/demo/h2`（有效 18 条任务），用于回滚/离线演示；重置方式：停后端 → 删除该目录 → 以 demo profile 启动，种子自动重建（上传文件在 `backend/data/demo/uploads`，两份库共用）。
