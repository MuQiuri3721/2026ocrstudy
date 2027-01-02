# 知阅启思 · 全学段多学科课程文档智能研学平台

面向大学生纸质试卷、作业与手写笔记的 AI 研学平台：拍照/相册/PDF 上传 → 透视矫正与页眉脱敏 → 分级 OCR / VLM 识别 → 双栏切分、红笔批改与题号结构化 → 34 学科知识点映射与 3 层先修链回溯 → 三层防幻觉引用双校验归因 → 学情看板与反事实沙盘 → FSRS 间隔复习与变式批改 → PDF / Obsidian / Anki 导出。手写笔记支持分段识别、逐段校对后进入双链知识库与 3D 知识星图。

> 更新日期：2027-01-02。当前版本 `v1.1.0`。公开演示环境：<https://zhiyue.dreamlast.cn>（HTTPS）。

## 一、当前状态

| 项目 | 当前口径 |
|---|---|
| 知识库 | 34 个学科分片（11 门大学理工/计算机核心课 + 23 门 K-12 扩展）；4,649 知识点、41,048 张知识卡片、6,634 条先修依赖边 |
| 前端 | Vue 3 + TypeScript + Vite 5 + Element Plus + ECharts + KaTeX + PWA；18 个测试文件 71 项通过 |
| 后端 | Java 17 + Spring Boot 3.2.5 + MyBatis-Plus 3.5.7；174 项测试中 173 通过、1 项外部短信探针条件跳过、0 失败 |
| AI 服务 | Python 3.11 + FastAPI + Celery 5.3 + OpenCV + FAISS + ONNX；281 项测试通过，语句覆盖率 86.15% |
| 运行环境 | 单台 2 核 4 GB CPU 云服务器可运行；8 GB 内存普通笔记本可完整启动；不依赖 GPU |
| 公网验证 | 真实账号登录、8 类工作台页面、核心读写/导出接口均已复测通过；真实手写样卷异步闭环有历史验收记录 |
| 移动端 | 响应式 PWA（手机 / 平板 / 桌面）；已完成 Capacitor Android 签名包构建（`v1.0.6`，18.37 MB），落地 `v1.0.5` 3D 无限球面知识星图与 `M-01..M-20`/`P-01..P-12` 专项抛光 |

## 二、工程结构

```text
zhiyue-qisi/
├─ backend/                 Java 业务后端（鉴权、任务、归因结果、看板、复习、导出）
├─ ai-service/              Python AI 微服务（预处理、OCR/VLM、检索、归因、变式、对话）
├─ frontend/                Vue 3 PWA（工作台、上传、归因台、复习、知识库、画像）
│  └─ android/              Capacitor Android 壳工程（后续真机打包用）
├─ data/knowledge/          34 个学科分片（taxonomy / chunks / 先修边 / FAISS 索引）
├─ deploy/                  Docker Compose、建表与种子 SQL
├─ docs/                    提交材料、评审报告、验证记录与交接文档
├─ tools/                   文档构建、同步、审计与演示素材脚本
├─ start_demo.ps1           本地 H2 演示模式一键启动
└─ start_prod.ps1           本地 MySQL + Redis + Celery 生产模式一键启动
```

## 三、架构总览

```text
浏览器 / PWA（手机、平板、桌面）
        │ HTTPS
        ▼
Spring Boot 业务后端 ── HMAC-SHA256 双向签名 ──► FastAPI AI 微服务
        │                                              │
        ├── MySQL / MariaDB（22 张业务表，16 张 user_id 隔离）  ├── Redis（验证码、频控、任务队列）
        └── Redis / Celery 异步任务状态                         └── FAISS + BM25 + ONNX 嵌入（34 学科分片）
```

- 统一响应：`{"code":0,"message":"ok","data":...,"traceId":"..."}`。
- 内部接口必须携带 `X-Timestamp`、`X-Trace-Id`、`X-Sign`，缺失或超窗返回 401。
- 用户业务表由 MyBatis-Plus 全局拦截器自动注入 `user_id`；跨用户访问返回 404。
- 所有密钥、邮箱、短信、模型配置均从环境变量读取，仓库不保存真实密钥。

## 四、快速启动

### 1. 本地演示模式（H2，零 MySQL / Redis / 外网）

```powershell
# 终端 1：后端 demo profile（H2 文件库 + 种子数据，端口 8080）
cd backend
mvn -q spring-boot:run "-Dspring-boot.run.profiles=demo"

# 终端 2：前端开发服务（端口 5173）
cd frontend
npm install
npm run dev -- --port 5173
```

也可以直接运行仓库根目录的 `.\start_demo.ps1`（自动检测 JAR/源码新旧并拉起服务）。

### 2. 本地生产模式（MySQL + Redis + Celery + 前端生产构建）

```powershell
.\start_prod.ps1
```

AI 服务单独启动（需在 `ai-service/.env` 配置模型 Key 与数据目录）：

```powershell
cd ai-service
.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
.\.venv\Scripts\celery.exe -A app.workers.celery_app.celery_app worker -Q vision,agent -c 1 -l info --pool=solo
```

关键环境变量见 [.env.example](.env.example)；本地非 Docker 运行时需把 `JAVA_CALLBACK_URL` 覆盖为回环地址，并把 `DATA_DIR` 指到 `backend/data`（demo 模式为 `backend/data/demo`）。

### 3. Docker Compose

```bash
cd deploy
cp ../.env.example ../.env   # 修改 JWT_SECRET、INTERNAL_SIGN_SECRET 等
docker compose up -d --build
# 8 GB 单机轻量版
docker compose -f docker-compose.lite.yml up -d --build
```

当前公网服务器采用本地原生进程（systemd + Nginx），不强制依赖 Docker。

## 五、自动化测试与评测

```powershell
# 前端
cd frontend
npm run test
npm run build

# 后端
cd backend
mvn -B test "-Djacoco.skip=true"

# AI 服务（pytest.ini 内含 85% 覆盖率门禁）
cd ai-service
.\.venv\Scripts\python.exe -m pytest tests -q
```

2026-12-30 本地复测：前端 18 文件 71 项通过；后端 174 项中 173 通过、1 项外部短信探针条件跳过、0 失败；AI 281 项通过，覆盖率 86.15%（合计 525 项通过）。评测脚本与报告见 `ai-service/scripts/` 与 `docs/EVAL_REPORT.md`（历史口径已标注）。

## 六、核心能力

1. **采集与预处理**：JPG/PNG/PDF（≤20 MB、≤50 页）校验，SHA-256 去重，EXIF 剥离，透视矫正、光照归一与页眉/密封线固定区脱敏。
2. **双档解析**：快档本地轻量 OCR + 版面启发式切题；精档逐题 VLM 复核，可选 MinerU 独立环境；输出统一结构化题目契约。
3. **知识归因**：34 学科分片、BM25 + FAISS 混合召回、三层防幻觉引用校验（相关性门控、ID 闭合、语义支撑下限），证据不足显式拒答。
4. **学习档案**：学情看板、可校准掌握度（贝叶斯平滑 + EMA、区间、ECE）、3 层先修根因链、反事实提分沙盘、五维画像、90 天热力图与多卷对比。
5. **复习与变式**：FSRS 队列、三档变式（0.80 / 1.00 / 1.20）、服务端逐行批改、自适应组卷、A4 错题卷 PDF、Anki `.apkg`、Obsidian Vault。
6. **知识库与对话**：手写笔记分段识别与校对入库、双链笔记、3D 知识星图、苏格拉底/直接讲解双模式、对话持久化。
7. **安全与工程**：图形验证码 + 短信/邮箱验证码、BCrypt、JWT、账号失败限流、16 表租户隔离、HMAC 内部签名、上传文件 30 天 TTL 自动清理。

## 七、文档入口

| 文档 | 说明 |
|---|---|
| [提交指南](docs/SUBMISSION_GUIDE.md) | 初赛主稿与六份提交材料入口、构建命令、统计口径 |
| [提交材料复查报告](docs/SUBMISSION_REVIEW_20261227.md) | 按官方模板逐份复查结果与修订记录 |
| [交付交接](docs/DELIVERY_HANDOFF.md) | 当前部署、验证状态、后续事项与已知边界 |
| [演示与口播稿](docs/DEMO_SCRIPT.md) / [5 分钟口播稿](docs/知阅启思-演示视频口播稿-5分钟.md) | 5 分钟演示流程与逐段旁白 |
| [技术答辩问答](docs/TECHNICAL_DEFENSE_QA.md) | 面向评委的架构、指标、安全与边界问答 |
| [发布检查清单](docs/RELEASE_CHECKLIST.md) | 构建、测试、部署与上线检查项 |
| [一键演示指南](docs/ONE_CLICK_DEMO_GUIDE.md) | 本地 H2 演示与录屏准备 |
| [评测报告](docs/EVAL_REPORT.md) | 检索、视觉、多学科分片基准（含历史口径说明） |

## 八、已知边界

- 复杂连笔手写、多行长解答与低质量拍摄仍可能漏提或识别错误；系统以低置信标注、双候选 LaTeX 校对与人工复核兜底，不宣称全场景准确。
- 真实手机短信收码、Anki 桌面客户端实际导入、多机型真机兼容性矩阵、OPPO 互联开放能力对接与独立用户长期试用仍待补充证据。
- 精档依赖云端 VLM/LLM，存在调用成本与延迟；快档可完全本地运行，MinerU 为可选增强，不可用时自动回退 OCR + VLM。
- 知识库中 23 门 K-12 分片为 CC BY-NC 4.0 非商用扩展，11 门大学核心课为自建原创；商业使用前需完成授权或替换。
