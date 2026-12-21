# 知阅启思 · 全学段多学科通用课程文档智能研学平台

面向初中 / 高中 / 大学纸质试卷与课程文档的智能研学系统：拍照上传 → 透视矫正与页眉 PII 脱敏 → 分级 OCR / VLM 识别 → 双栏切分与红笔批改结构化 → 多学科知识点映射与 3 层先修链回溯 → 三层防幻觉引用双校验归因 → 学情诊断看板 → FSRS 间隔复习排程 → 打印级 PDF 与 Obsidian Markdown 导出；并支持**手写笔记整页识别 → 逐段校对 → 一键存入双链知识库**。

当前版本：`v1.0.0`。后端（SpringBoot 3.2）、AI 服务（FastAPI + Celery）、前端（Vue 3 + TypeScript）、**小学 / 初中 / 高中 / 大学 30 个学科分片包（注册表合计 4,556 知识点 / 40,448 卡片 / 6,531 先修边；其他历史统计口径见评测报告）**已构成可运行平台。参赛场景优先验证大学生的纸质试卷与课程笔记整理；其中大学侧演示聚焦高数、线代、大物、数电、模电、408 与程序设计。其余学段的知识包是可扩展底座，不等于全部已经完成真实用户试用。快 / 精双档解析仍有复杂手写串段、拒答与人工校对边界；实验指标须按样本类型解读。

---

## 一、工程结构

```text
zhiyue-qisi/
├─ frontend/            Vue 3 + Vite + TypeScript + Element Plus + ECharts + KaTeX + Vitest
├─ backend/             SpringBoot 3.2 + Spring Security + MyBatis-Plus（16 表 user_id 租户隔离）
├─ ai-service/          FastAPI + Celery（vision / agent 双队列，OpenCV + FAISS + 三层引用校验）
├─ data/                30 学科分片（subjects/<code>/{taxonomy,chunks,index}）与 K-12 全量导入源
├─ deploy/              MySQL 22 表 DDL（init.sql）、seed_demo.sql、seed_knowledge_full.sql（全量知识图谱）、Docker Compose（完整版 / 8GB Lite）、Nginx
└─ docs/                OpenAPI 3.0 契约、评测报告、3 分钟演示脚本、代码卫生审计、开源协议归档与规划文档（docs/planning）
```

> 正式提交材料统一从 [docs/SUBMISSION_GUIDE.md](docs/SUBMISSION_GUIDE.md) 进入，六份正文与 PDF 位于 [`docs/submission/`](docs/submission/)。本轮缺陷、修复、最新自动化与浏览器验证、部署状态见 [项目复查记录](docs/PROJECT_FIX_VERIFICATION_20261222.md)。`docs/plan/` 与 `docs/planning/` 中注明历史的方案仅供追溯；当前制作计划书便捷副本的源关系见提交指南；既有PPT和逐页演练稿均为历史参考，不属于本轮文档交付。

---

## 二、架构总览与环境要求

```text
Vue 3 + Element Plus + ECharts + KaTeX（学术出版物风格前端工作台）
              │ HTTPS
           Nginx（静态托管 / 反向代理 / 限流）
              │
   SpringBoot 3.2（认证 / 文件 / 8 态任务状态机 / 学情 / FSRS / 导出）
      │                │                     │
   MySQL 8 / H2     Redis 7          HTTP + 双向 HMAC-SHA256
                                             │
                               FastAPI（受理 / 状态查询）
                                             │
                               Celery（vision / agent 双队列）
                                │                         │
                      OpenCV / 双栏切分 / OCR     FAISS / 先修 BFS / 引用双校验
```

| 组件 | 推荐版本 | 说明 |
|---|---|---|
| JDK | 17 / 21 | 编译目标 `--release 17` |
| Maven | 3.9+ | 后端构建与测试 |
| Node.js | 20 / 24 LTS | 前端开发、Vitest 单测与 Vite 构建 |
| Python | 3.11+ | AI 服务、FAISS 建库与评测脚本 |
| MySQL / MariaDB | 8.0 | 生产持久化（驱动采用 LGPL-2.1 `mariadb-java-client`） |
| Redis | 7.x | 验证码、限流与 Celery Broker |
| Docker | 24+（可选） | 一键容器化部署（含 8 GB 内存 Lite 编排） |

---

## 三、快速启动

### 0. 多端适配（移动终端优先）

赛题面向移动终端，前端按四档视口做了适配。新增代码的断点基准收敛在 `src/styles/responsive.css`（`--bp-*` 变量）与 `src/composables/useViewport.ts`（单一真源，resize 监听为模块级单例）两处——此前全项目散落 13 个断点值、页面之间互不对齐。**注：CSS 媒体查询不支持 `var()`，既有页面的局部断点未强制迁移**（避免大面积回归），本次新增与改动一律走新基线。

| 视口 | 断点 | 导航形态 | 关键处理 |
|---|---|---|---|
| 手机 | ≤560px | 汉堡 + **抽屉式侧栏**（带遮罩、抽屉内导航纵向排列、打开时锁背景滚动） | 顶栏显示当前页标题与学科名；原卷 bbox 缩放按钮放宽到 44px；隐藏无意义的 Enter/Shift+Enter 键位提示 |
| 窄屏 | ≤900px | 顶部**横向滚动标签栏** | 刘海屏与底部横条安全区避让；触摸目标最小 44px |
| 平板 | ≤1024px | 侧栏收成图标条 | 表格与图表降列 |
| 桌面 | >1024px | 完整侧栏 | 桌面不受窄屏规则影响 |

全局还补齐了：动态视口高度（`100dvh`，避免移动端地址栏收放留白）、`safe-area-inset` 安全区、iOS 添加到主屏的 PWA meta（`viewport-fit=cover`）、Element Plus 弹层与表格的窄屏宽度、触摸设备禁用 hover 残留高亮。

> 实测：8 个页面 × 4 档视口共 32 组组合，**页面级横向溢出均为 0px**，手机与平板端**小于 32px 的触摸目标为 0**，placeholder 与文本裁剪、console 错误、资源加载失败均为 0。截图存档见工作区 `.screenshots/multi-end-20261217/`。
>
> 窄屏另有两处已修：上传页表单项的固定宽度在单列布局下会变成固定高度（曾撑出约 140px 空洞），历史页筛选区在手机竖屏改为上下排列（曾把 placeholder 裁掉半行）。
> 性能方面另有一轮零视觉变化优化（媒体查询缓存、指针事件 rAF 合并、ECharts resize 节流、解析轮询增量更新、画布滚动让帧），详见交接文档 §3.5。
>
> **卡顿自查**：若浏览器里出现「滚动卡 / 切页卡」，先按交接文档 §3.8 走一遍 —— 实测根因有两个：① 标签页跑的是旧构建（vite preview 不热更新，现在应用会自己检测并弹出「立即刷新」）；② 浏览器扩展注入脚本（AI 浏览器助手类扩展实测能把 238 FPS 打到 1–80 FPS）。

### 1. 一键本地 Demo（零 MySQL / Redis / 外网，推荐答辩演示）

```powershell
# 后端（H2 内存库 + 自动注入演示种子数据）
cd backend
mvn -q spring-boot:run "-Dspring-boot.run.profiles=demo"

# 新开终端启动前端（自动代理 /api 至 localhost:8080）
cd frontend
npm install
npm run dev
```

访问 `http://localhost:5173`，支持**离线演示模式**与**实时后端 API（`/api`）**一键切换；实时演示账号：`demo` / `demo1234`。

> 已部署的公网演示环境：**<https://zhiyue.dreamlast.cn>**（HTTPS + PWA 可安装，`muqiuri / 12345678`、`demo / demo1234` 均可登录）。服务器部署与运维细节见 [docs/DELIVERY_HANDOFF.md](docs/DELIVERY_HANDOFF.md) §2.1。

### 2. AI 服务本地启动（支持离线 PaddleOCR / RapidOCR 真识卷 + 一键接真实 VLM/LLM）

```powershell
cd ai-service
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 可选：需要更强的中文复杂版式能力时，再装本地 PaddleOCR（默认 PP-OCRv5）
# 依赖约 1 GB；本机主 venv 已装入 paddleocr 3.8.0 + paddlepaddle 3.3.1
# 实测 P01 单页 18 块 / 平均置信度 0.985 / 首轮 12.9s（含建模型），双栏 P02 14 块 / 7.1s
# 未安装时 OCR_PROVIDER=paddleocr 会自动回退 RapidOCR；Docker 镜像默认不含 Paddle，容器内仍走 RapidOCR
# 模型缓存默认落在 C:\Users\<用户>\.paddlex（约 230 MB），可用 PADDLE_PDX_CACHE_HOME 指到其他盘
# Windows CPU 默认使用 mobile 双模型并关闭 oneDNN（PADDLEOCR_ENABLE_MKLDNN=false）
# Paddle 与 ONNX 各自链接不同 OpenMP 运行时，服务入口已自动设置 KMP_DUPLICATE_LIB_OK=TRUE，
# 避免「PaddleOCR + bge ONNX 检索」同进程加载时触发 OMP Error #15 崩溃
.\.venv\Scripts\python.exe -m pip install -r requirements-ocr-paddle.txt

# 方式 2A：单进程 Inline 模式（零 Redis，推荐本地真卷实测）
# 在 ai-service/.env 中配置 OCR_PROVIDER=auto（推荐：按「百度云 → Umi-OCR → PaddleOCR → RapidOCR」自动回退；
# 本机装有 PaddleOCR 时解析为 Paddle，Docker 镜像内自动落 RapidOCR），也可显式指定单个引擎
# 本地联调：让 AI 服务能找到 Java 落盘的上传文件
# demo(H2) 后端用 backend/data/demo；常规后端用 backend/data（路径不一致会明确报错，避免空白页假成功）
$env:DATA_DIR='..\backend\data\demo'
# 并按需填入 VLM_API_KEY / LLM_API_KEY（推荐阿里云百炼 1 个 Key 同时跑 qwen-vl-ocr + qwen-plus）
$env:INLINE_EXEC_MODE='true'
$env:OCR_PROVIDER='auto'
# 本机直接跑（非 Docker）必须覆盖回调地址：根 .env 里是 Docker 服务名 backend，
# 本机 DNS 解析不了，AI 完成回调发不出去，任务会卡在 GENERATING 80%
$env:JAVA_CALLBACK_URL='http://127.0.0.1:8080/internal/callback'
# PaddleOCR 可选参数：PADDLEOCR_LANG=ch、PADDLEOCR_DEVICE=cpu、PADDLEOCR_VERSION=PP-OCRv5
# 默认自动发现仓库内置的 bge-small-zh-v1.5 ONNX（512 维，CLS pooling）
# 也可用环境变量覆盖模型路径；文件缺失或加载失败时降级为 2048 维确定性哈希向量
# $env:EMBEDDING_MODEL_PATH='D:\models\bge-small-zh\model.onnx'
# $env:EMBEDDING_TOKENIZER_PATH='D:\models\bge-small-zh\tokenizer.json'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000

# 可选：精档解析 MinerU（独立环境，CPU 可跑；未安装时精档自动回退「OCR + VLM 精读」）
# 注意：PyPI 上 mineru 4.x 已不是同一产品，必须锁 2.x（本项目验证 2.7.6）
#   py -3.11 -m venv E:\tools\mineru2-venv
#   E:\tools\mineru2-venv\Scripts\python.exe -m pip install "mineru[core]==2.7.6"
#   E:\tools\mineru2-venv\Scripts\mineru-models-download.exe -s modelscope -m pipeline
#   $env:MINERU_EXE='E:\tools\mineru2-venv\Scripts\mineru.exe'
#   $env:MINERU_ENABLED='0'   # 需要关闭 MinerU 时设置
# 详见 docs/PRECISE_PARSE_MINERU.md（含实测耗时与回退策略）

# 方式 2B：标准 Redis + Celery 双队列模式
$env:REDIS_HOST='localhost'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```

> OCR 引擎选择：`paddleocr`（PP-OCRv5，默认 mobile 双模型 + 关闭 oneDNN，中文复杂版式 / 竖排 / 手写更强）、`rapidocr`（PP-OCRv4 ONNX，轻量默认）、`baidu_paper` / `baidu_general`（云端高精度）、`umi_ocr`（本机服务）、`mock_demo`（须显式选择的无依赖演示）。默认 `auto` 只在真实引擎间回退；缺少引擎或配置拼写错误会明确报错，不会生成演示答案。PaddleOCR-VL 与 PP-StructureV3 建议独立部署推理服务后经 VLM/HTTP 适配层接入，不与进程内 PP-OCRv5 文本管线混跑。

另开终端启动 Celery Worker（Windows 须使用 `--pool=solo`）：

```powershell
cd ai-service
$env:REDIS_HOST='localhost'
.\.venv\Scripts\celery.exe -A app.workers.celery_app.celery_app worker -Q vision,agent -c 1 -l info --pool=solo
```

健康检查：`GET http://localhost:8000/health`

### 2B. 本地生产模式（MySQL + Redis + Celery，不使用 Docker）

前提：本机 MySQL 8（3306）与 Redis（6379）服务已启动，根目录 `.env` 已配置 `MYSQL_* / REDIS_* / JWT_SECRET / INTERNAL_SIGN_SECRET`。

```powershell
cd zhiyue-qisi
.\start_prod.ps1              # 自动构建后端 JAR 与前端 dist，再启动 4 个进程
.\start_prod.ps1 -NoBrowser   # 不自动打开浏览器
.\start_prod.ps1 -Stop        # 停止全部进程
```

- 启动内容：FastAPI（生产队列模式）、Celery worker（vision / agent 双队列，Windows 使用 `--pool=solo`）、SpringBoot（MySQL + Redis）、前端 `vite preview`（5173，自带 `/api` 代理）
- 日志：`.cache/prod/`（backend / ai-api / celery / frontend）
- 首次部署需先建库并导入 `deploy/init.sql` + `seed_demo.sql` + `seed_knowledge_full.sql`，业务账号使用 `.env` 中的 `MYSQL_USER`（仅授权 `zhiyue_qisi` 库）
- 与 Docker 版的差异：不包含 Nginx / HTTPS / 容器自启，进程守护需自行配置 Windows 计划任务

### 3. 生产数据库初始化与 Docker Compose 部署

```powershell
# 手动初始化 MySQL 表结构（若非 Docker 首次挂载）
# 必须指定 utf8mb4，否则中文会被客户端按 latin1 双重编码
mysql --default-character-set=utf8mb4 -uroot -p < deploy/init.sql
mysql --default-character-set=utf8mb4 -uroot -p zhiyue_qisi < deploy/seed_demo.sql
mysql --default-character-set=utf8mb4 -uroot -p zhiyue_qisi < deploy/seed_knowledge_full.sql

# 首次部署后生成 4 张演示卷页图（T-DEMO-001~004 引用的 demo/paper-*.png 不入库，
# 缺图时任务详情页的原卷页图接口返回 404，其余题目/归因数据不受影响）
python tools/gen_demo_pages.py

# 全新克隆首次部署前置步骤：生成 30 学科向量索引
# data/knowledge/subjects/*/index/ 下的 faiss.index 与 vectors.npy（合计约 152 MB）不入库，
# 缺少索引时上传任务会在检索阶段报「学科分片不存在或未构建索引」
cd ai-service
.\.venv\Scripts\python.exe scripts/build_index.py --multi-subject
cd ..

# Docker Compose 一键部署（完整版）
# .env 必须放在仓库根目录（compose 通过 env_file: ../.env 读取）；JWT_SECRET 与 INTERNAL_SIGN_SECRET 必须换成随机值
Copy-Item .env.example .env
cd deploy
docker compose up -d --build

# 8 GB 内存单机 Lite 编排
docker compose -f docker-compose.lite.yml up -d --build
```

启动完成后：完整版访问 `http://localhost`（默认 80），Lite 版访问 `http://localhost:18088`；如需改端口，在执行 compose 前设置 `$env:HTTP_PORT=xxxx`（`.env.example` 已默认 `18088`，避开 Windows 保留段）。首次启动会自动执行 01 建表 → 02 demo 账号/30 学科配置 → 03 全量知识图谱；若沿用旧数据卷，03 不会重跑，需 `docker compose down -v` 或手工导入 `deploy/seed_knowledge_full.sql`。停止服务用 `docker compose down`，清空数据库重来用 `docker compose down -v`。注意：前端「离线演示」使用浏览器本地数据，要体验 30 学科、真实入库与千问链路，请用 `demo / demo1234` 真实登录或切到实时模式。

> **Windows 端口提示**：若启动报 `ports are not available ... forbidden by its access permissions`，通常是 Hyper-V/WinNAT 保留了 `7998–8097` 等端口段（旧默认 `8088` 正好落在其中）。用 `netsh interface ipv4 show excludedportrange protocol=tcp` 查看，改 `$env:HTTP_PORT=18089`（或其他非保留端口）即可；此前 24 学科整栈即在 `18089` 上完成验收。

---

## 四、自动化测试与评测复现

```powershell
# 1. 前端：Vitest 单元测试 + TypeScript 类型检查与生产构建
cd frontend
npm test
npm run build

# 2. 后端：SpringBoot 单元测试、水平越权渗透测试与并发幂等压测
cd backend
mvn test

# 3. AI 服务：视觉管线、FAISS + BM25 混合检索、先修 BFS 与三层引用校验全量测试
#    pytest.ini 自动执行 pytest-cov 覆盖率门禁（≥ 85%）
cd ai-service
.\.venv\Scripts\python.exe -m pytest tests -v

# 3.1 多学科分片知识库重建（首次或知识数据更新时执行）
.\.venv\Scripts\python.exe scripts/import_taxonomy.py --multi-subject
.\.venv\Scripts\python.exe scripts/generate_cards.py --multi-subject
.\.venv\Scripts\python.exe scripts/build_index.py --multi-subject

# 4. 评测报告重建：先跑七类指标（第一~三章），再按序追加视觉 / PDF / 多学科分片章节
.\.venv\Scripts\python.exe scripts/run_eval.py --output ../docs/EVAL_REPORT.md
.\.venv\Scripts\python.exe scripts/generate_sample_papers.py
.\.venv\Scripts\python.exe scripts/run_vision_batch_eval.py
.\.venv\Scripts\python.exe scripts/eval_multipage_pdf.py
.\.venv\Scripts\python.exe scripts/bench_faiss.py --multi-subject --report ../docs/EVAL_REPORT.md
.\.venv\Scripts\python.exe scripts/audit_hygiene.py

# 5. 多学科跨进程 HMAC 闭环（真实拉起 FastAPI + SpringBoot demo）
.\.venv\Scripts\python.exe scripts/e2e_cross_service.py --mode inline --subject physics_high
.\.venv\Scripts\python.exe scripts/e2e_cross_service.py --mode inline --subject cs_408

# 5.1 最终全链路验收（画像 / Obsidian / 多轮苏格拉底 / 真批改 / 自适应组卷 / 完整试卷流水线）
.\.venv\Scripts\python.exe scripts/final_acceptance.py

# 6. Docker Compose 语法校验
cd deploy
docker compose -f docker-compose.yml config --quiet
docker compose -f docker-compose.lite.yml config --quiet
```

---

## 五、核心实测指标摘要

详见 [docs/EVAL_REPORT.md](docs/EVAL_REPORT.md)、[docs/RELEASE_CHECKLIST.md](docs/RELEASE_CHECKLIST.md) 与 [docs/CODE_HYGIENE.md](docs/CODE_HYGIENE.md)：

- **多学科知识图谱与检索**：已落地 **30 个学科包（小学 / 初中 / 高中 / 大学，含 408 与 2026-12 新增的模拟电子、数字电子、大学物理、程序设计、高等数学、线性代数）**，合计 **4,556 知识点 / 40,448 张知识卡片 / 6,531 条先修边**；卡片层除定义、掌握标准、定位、方法与误区外，还包含 **13,014 道真实题解** 与 **4,534 条课标原文**（由 `fetch_cn_taxonomy.py` + `enrich_knowledge_chunks.py` 对齐 cn-math-taxonomy 开源课程图谱，CC BY-NC 4.0）；向量层默认使用仓库内置 **bge-small-zh-v1.5 ONNX（512 维，CLS pooling + 查询指令）**，30 包 FAISS `IndexFlatIP` 重建后单科编码+检索 `P95 7.09–11.49 ms`（新增包实测 9.44–12.37 ms），按学科 LRU ≤ 3 懒加载；索引文件合计 79.00 MB、最大三片合计 19.63 MB，附加 FAISS 后释放 NumPy 向量副本，满足 8 GB Lite；检索层叠加向量化 BM25 混合重排，混合检索 `P95 11.57–18.70 ms`（含在线编码）、自查询 `Recall@5 100%`，融合分不低于原余弦分，0.20 召回阈值语义不变。
- **60 题评测基准**：双栏切分准确率 `100.0%`，红笔批改召回 `100.0%`，知识点 Top-3 `97.73%` / Top-5 `97.73%`，端到端（含 ONNX 编码与三层校验）`P95 29.2 ms`。
- **多学科语义改写评测**：千问生成 90 条不含知识点原词的同义提问，覆盖 9 个学科，混合检索 `Recall@5 78.89%`、稳态 `P95 13.08 ms`，报告见 [docs/SEMANTIC_EVAL_REPORT.md](docs/SEMANTIC_EVAL_REPORT.md)。
- **防幻觉消融实验**：启用三层引用校验（检索阈值 + ID 闭合 + 语义支撑度校验，超限拒答）后，越界引用率由 Baseline `4.55%` 降至 `0.00%`。
- **多学科跨进程闭环**：`physics_high` 与 `cs_408` 真实拉起 Java + Python，16/16 步 PASS；题目知识点与引用 chunk_code 全部归属对应学科分片，Markdown 导出 5,060 / 4,673 字节。
- **安全与性能压测**：MyBatis-Plus 16 表 `user_id` 白名单隔离跨用户越权全部返回 `404`；伪装 `.exe` 改后缀 `.jpg` 文件 100% 拦截；5 线程并发创建严格幂等；并发读接口实测 `P50 11 ms` / `P95 19–24 ms`。
- **最终全链路验收**：`scripts/final_acceptance.py` 真实拉起 Java demo + FastAPI，**28/28 项 PASS**（2026-12-15 重跑：30 学科配置、全量卡片回跳、知识点与先修图、画像、打卡、星图、Vault 同步、批注回流、多轮苏格拉底、学科对话双模式与引用闭合、真批改、自适应组卷、完整试卷流水线、Anki `.apkg` 77 notes / 77 cards、PDF 复习卷 48,035 bytes、5 份试卷成长对比、90 天热力图 26 events），报告见 [docs/FINAL_ACCEPTANCE_REPORT.md](docs/FINAL_ACCEPTANCE_REPORT.md)；浏览器真实登录 E2E（demo 账号 + H2/8080 + Vite/5173）实测通过：多学科知识包、`/task/4` 引用抽屉回跳知识卡、`/profile` 五维画像与 Obsidian 均正常。
- **当前回归、修复与上线（2026-12-22）**：前端60项及生产构建通过；后端162项中161通过、1项短信探针跳过，0失败，覆盖率门禁通过，package 在干净工作目录构建成功；AI全量259项通过、覆盖率86.88%；线上登录、看板/历史/复习/知识库/画像/上传/对话/任务工作台共9页实测0控制台/API错误，并以专用 QA 账号完成任务1030真实手写样卷上传→Celery→OCR/归因（SUCCEEDED，原图2/2）。新版已部署公网，备份在 `/opt/zhiyue/backups/pre-4a8dfa0-20261222005648`；真实手机收码、复杂手写/多设备与独立用户试用仍需项目方补充。详情见 [12/22修复验收记录](docs/PROJECT_FIX_VERIFICATION_20261222.md)。
- **历史基线（2026-12-21发布版）**：修复前自动化基线为前端47、AI250、后端152项通过及1项跳过（合计449通过、1跳过）；该基线不代替本轮新结果。公网历史版本的10类只读接口返回200；旧隔离账号 `qa_high_01` 在生产库不存在（登录401），另建专用 QA 账号后以合成样卷完成一次上传、队列解析、校对、重新归因、复习评分和三类导出；它不代表真实手写和全部设备。证据见 [docs/FUNCTION_VERIFICATION_20261221.pdf](docs/FUNCTION_VERIFICATION_20261221.pdf)（[LaTeX 源](docs/FUNCTION_VERIFICATION_20261221.tex)）。12/17等历史结果仅保留为当次证据，不与当前回归混算。
- **Docker 整栈（24 包时点实测）**：12/12 HTTP 验收 PASS（24 科、卡片回跳、五维画像、`qwen-plus` 学科对话、Anki/PDF/热力图/成长对比，以及 MySQL + Redis + Celery + 真实模型的完整试卷流水线，终态 PARTIAL + 4 题 4 引用，1 条拒答属三层引用校验预期）。此后 registry 已扩展至 28 包（4,500 知识点 / 40,066 卡片 / 6,466 先修边，`deploy/seed_demo.sql` 与 `seed_knowledge_full.sql` 已同步），新增 4 包索引已在宿主机重建并通过检索冒烟，Docker 全栈复验待重跑。Windows 的 `7998–8097` 被 Hyper-V 保留，`HTTP_PORT=8088` 会绑定失败，实测改用 `18089` 通过。
- **真实公开试卷评测**：`data/samples/real/` 收入 3 份公开高考数学真题 PDF（CC BY 4.0，含署名说明），经 Docker 全栈跑通上传 → 脱敏 → OCR → 归因 → 引用落库，3 份全部 `SUCCEEDED`、每份 2 题 2 条带引用归因，耗时 27.4–45.6s，报告见 [docs/REAL_PAPER_EVAL.md](docs/REAL_PAPER_EVAL.md)。

### Wave 6 深度创新闭环

- **五维个人认知画像**：`GET /api/profile/overview` 返回五维雷达、认知原型、错因 DNA、高杠杆靶点、7 日攻坚处方、打卡进度与跨学科能力矩阵；`POST /api/profile/plan/checkin` 打卡 upsert 并计算连续完成天数。
- **AI 个性化导师评语**：`POST /internal/profile-insight`（HMAC）有 Key 时调用 qwen-plus 生成 3 条带数据证据评语，无 Key 自动确定性降级。
- **Obsidian 双向知识库**：`/api/export/obsidian/{preview,vault,merge,graph,sync-local,import-notes}` 与 `GET /api/notes` 支持双链星图、受控本地直写（拒绝路径穿越）、手写批注无损合并与反向回流落库。
- **持久化多轮苏格拉底**：`/api/questions/{id}/socratic` 自动携带历史对话并落库，`GET/DELETE .../history` 支持回放与重置；1/2 阶不剧透、3 阶完整溯源。
- **AI 学科对话（新增）**：`POST /api/chat` 无状态转发到 Python `/internal/chat`，支持「苏格拉底引导 / 直接讲解」两种模式；每次回复先按当前学科分片检索 4 张知识卡，再校验引用编号；前端 `/chat` 页面提供会话栏、模式切换、ASCII 等待动效与知识卡回跳，对话仅保存在本机浏览器。
- **AI 变式真批改 + 自适应组卷**：`/api/variants/{id}/practice` 支持 `userAnswer` 真批改并按 score/100 连续更新掌握度，wrong/partial 自动幂等入 FSRS；`POST /api/quiz/adaptive/generate` 按高杠杆薄弱点组装个性化微测验。

### Wave 7 学习资产与成长分析闭环

- **Anki 真实记忆卡包**：`GET /api/export/anki/apkg` 生成标准 Anki 2.1 `.apkg`，ZIP 内是真实 SQLite `collection.anki2`（`col/notes/cards/revlog/graves` + `media`），按学科/章节分 deck，标签含 `zhiyue::<subject>` 与 `kp::<kpCode>`。
- **A4 错题纸质复习卷**：`GET /api/export/practice-sheet/{preview,pdf}` 返回结构化题组与朴素黑白 PDF；PDFBox 3.0.2 + ZXing 3.5.3，中文字体自动探测并对 `²/≤/×` 等缺字形逐字降级，卷首与逐题二维码回链任务/复习页。
- **多卷成长对比 + 90 天热力图**：`GET /api/analytics/exam-comparison` 按时间正序对比多份试卷，识别已攻克考点与顽固盲点；`GET /api/analytics/study-heatmap` 聚合任务、复习、掌握度快照、打卡、苏格拉底五类事件，返回连续学习天数与五级热力等级。
- **AI 考前冲刺教练**：`POST /internal/growth-report`（HMAC）有 Key 时调用 qwen-plus 生成结构化冲刺策略，无 Key 时按真实 `conqueredKps / recurringWeakKps / accuracyDelta` 确定性降级；`exam-comparison` 响应自动带 `coachReport`。

### 2026-12 交付增强（Wave 8）

- **短信双因子注册**：手机号 + 短信验证码是必填通道，邮箱可选；发送短信前强制校验图形码，60 秒冷却 + 每日 5 条上限；短信发送支持 `log` / `aliyun`（RPC 签名直连）/ `webhook` 三种实现，测试覆盖注册全流程与频率限制。
- **快 / 精双档解析（默认精档）**：`POST /api/tasks` 支持 `parseMode=fast|precise`，**缺省即 precise**，显式传 `fast` 才降档。快档＝OpenCV 预处理 + OCR + 启发式切题；精档＝OCR + 逐题 VLM 精读，一次外呼提取「印刷题干 + 手写作答」。历史合成卷快档视觉 P50/P95 为3.81/6.13秒，不含在线归因；精档视觉样例约10–11秒/页，完整流程受队列、题量、模型及重试影响，不作为统一耗时承诺。MinerU 可选但默认关闭，任一步失败不拖垮整单，详见 [docs/PRECISE_PARSE_MINERU.md](docs/PRECISE_PARSE_MINERU.md) 与 [docs/DELIVERY_HANDOFF.md](docs/DELIVERY_HANDOFF.md)。
- **手写友好**：精档把手写作答单独还原（answered 评测集召回 0.84，快档 0.68）；红笔检测增加饱和度/亮度门槛，肤色手指、红色印章、暗色桌面不再被误判成批改痕迹；服务启动自动预热 OCR，手机实拍单页约 22s。
- **可校准预测与 What-if 沙盘**：`GET /api/mastery/prediction` 返回每个知识点的下次答对概率、把握度区间与回测校准误差 ECE；`GET /api/mastery/what-if/{code}` 按先修缺口与传导系数折算补齐后的提升空间，并逐项列出贡献。
- **移动端工作台适配**：窄屏下侧栏折叠、任务详情与上传流程重排，保留真实登录与离线演示两种入口。
- **4 个大学工科知识包**：模拟电子技术、数字电子技术、大学物理、程序设计基础（C 语言），合计 173 知识点 / 1,112 张卡片 / 197 条先修边，索引已按 bge 512 维重建并通过检索冒烟。

### 2026-12 交付增强（Wave 9：手写笔记与全站数据一致性）

- **手写笔记识别通道**：`POST /api/notes/ocr` 把整页手写照片按横向分段（默认 2 段、8% 重叠、长边 1600）交给 `qwen3.5-ocr`，并对失控输出（`\quad` 泛滥、整行重复、非法转义、内容过短）自动对半重切、必要时回退 `qwen-vl-ocr`；返回 Markdown + 分段统计 + 告警，前端提供源码视图逐段校对。
- **一键存入双链知识库**：`POST /api/notes` 把校对后的正文写入 `user_study_note`（`source=handwritten-note`），知识库「我的笔记」抽屉可直接查看并渲染公式；支持一次最多 6 张笔记的批量队列。
- **知识库可用性兜底**：vault 为空时不再留白，给出「双链笔记由解析成功的试卷自动生成」的说明与上传/导入入口；图谱接口失败时展示可重试的失败态，并在切到星图 tab 时自动补拉。
- **知识星图可读性**：节点 ≤ 4 时改用固定环形坐标、放大节点、常显标签，避免两个骨架节点散在 480px 画布上看起来是空白；头部同步显示节点/边数与稀疏提示。
- **报告薄弱知识点结构化**：`GET /api/tasks/{id}/analysis` 的 `weakPoints` 由 kpCode 数组升级为带名称/章节/掌握度/考纲权重/错题数并按优先级降序的对象数组；无错题或无薄弱点时页面显示说明文案而不是空表格。
- **待复习口径统一**：`GET /api/mastery/overview` 新增真实 `dueReviewCount`（`review_item.due_at <= NOW()`，与 `/api/review/today` 同口径），修掉看板数字与复习页条数对不上的问题。
- **原卷页图与题框精度**：`GET /api/tasks/{id}/questions` 增补 `pageWidth/pageHeight`，前端按页图真实宽高分别归一化题框，A4 卷不再整体下移约 40%；种子演示卷页图可用 `tools/gen_demo_pages.py` 复现生成。
- **检索与交互修正**：历史试卷搜索范围纳入学科名（搜「物理」「数学」可命中），看板柱状图轨道改为低透明度浅色，避免深色轨道在深底上糊成一根悬垂黑柱。

---

## 六、关键接口与工程约定

完整 **59 条路径 / 65 个操作**（含 Wave 7 的 Anki/PDF、成长对比、热力图与 AI 冲刺教练，学科 AI 对话与会话持久化，短信双因子注册、可校准预测 / What-if、手写笔记识别与入库，以及全部内部 HMAC 接口）契约见 [docs/openapi.yaml](docs/openapi.yaml)：

- **F0 学科配置**：`GET /api/subjects?stage=` 公开返回启用学科（学段、类别、知识点 / 卡片 / 先修边规模与数学公式标记）
- **F1 认证鉴权**：`/api/auth/{captcha, code/email, register, login, me}`
- **F2–F3 上传与 8 态任务**：`/api/files`、`/api/tasks`（含 `retry` / `reanalyze` / 逻辑删除）
- **F5–F11 题目、人工校对与双校验归因**：`/api/tasks/{id}/{questions, analysis, variants, export/markdown}`、`/api/questions/{id}`（保留 `original_stem` / `original_answer`）、`/api/chunks/{chunkCode}`、`/api/kp/{kpCode}/prerequisites`；`questions` 额外返回 `pageWidth/pageHeight` 供前端按页图尺寸归一化题框，`analysis.weakPoints` 为已补全名称/章节/掌握度/权重的对象数组
- **F12–F14 学情看板与 FSRS 复习**：`/api/mastery/{overview, trend}`、`/api/review/{today, {id}/rate}`；`overview.dueReviewCount` 与 `review/today` 条数同口径
- **F15 画像与 7 日计划**：`GET /api/profile/overview`、`POST /api/profile/plan/checkin`
- **F16 Obsidian 双向同步**：`/api/export/obsidian/{preview, vault, merge, graph, sync-local, import-notes}`、`GET /api/notes`、`POST /api/notes`（手写笔记入库）、`POST /api/notes/ocr`（整页手写识别）
- **F17 多轮苏格拉底**：`POST /api/questions/{id}/socratic`、`GET/DELETE /api/questions/{id}/socratic/history`
- **F18 学科 AI 对话**：`POST /api/chat`（`mode=socratic|direct`，无状态；历史由前端本地保存）
- **F18 AI 变式真批改**：`POST /api/variants/{id}/practice`（`userAnswer` 真批改 / `result` 兼容模式）
- **F19 自适应组卷**：`POST /api/quiz/adaptive/generate`
- **内部跨语言通信**：`POST /internal/tasks`、`GET /internal/tasks/{taskNo}`、`POST /internal/callback`、`POST /internal/profile-insight`、`POST /internal/grade-variant`，强制 `X-Sign = HMAC-SHA256(timestamp + "\n" + raw_body, secret)` 与 ±300 秒防重放，失败回调携带 `X-Trace-Id` 落库 `task_dead_letter`。

---

## 七、开源合规与交付文档

- 第三方依赖许可证清单与原文归档：[docs/licenses/THIRD_PARTY_LICENSES.md](docs/licenses/THIRD_PARTY_LICENSES.md)（全栈商业友好协议，零 GPL-3.0 / AGPL-3.0，未引入 PyMuPDF 与 PyTorch）。
- 3 分钟答辩演示与断网兜底脚本：[docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md)。
- 已知外部依赖边界：离线演示与自动化测试默认采用 `mock_demo` OCR 与确定性本地分析器；在 `.env` 配置真实 `OCR_*` / `LLM_API_KEY` 后可无缝切换云端模型；`cn-math-taxonomy` 遵循 CC BY-NC 4.0，仅限比赛署名使用，商业交付前需替换为自建语料。
