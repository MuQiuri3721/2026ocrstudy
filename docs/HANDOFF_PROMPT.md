# 知阅启思项目 · 给下一个 AI 的交接提示词

> 把下面整段复制给另一个 AI，或直接让它读本文件。

---

你在接手一个**已经能跑起来的全栈项目**「知阅启思——多模态课程文档智能研学助手」，参赛 **第二十届全国大学生软件创新大赛**。请先读完本提示，再动手改代码。

## 1. 比赛关键信息

- **比赛**：第二十届全国大学生软件创新大赛；主办：示范性软件学院联盟（PSE）；承办：西北工业大学；支持单位含 OPPO 等。
- **赛题**：赛题一「AI 赋能学习生产力——面向移动终端的场景创新」。**移动终端优先**（手机拍照 → 上传 → 分析 → 反馈）。本项目原本更贴示例方向③「学习过程反馈/错题归因」，兼顾②「个人学习资料长期积累」。
- **官网/报名**：https://www.swcontest.com.cn （报名系统）；也可从联盟官网 https://www.pses.com.cn →「联盟大赛 → 全国大学生软件创新大赛 → 报名入口」进入。
- **赛程**（2026-10-30 启动）：
  - 报名 + 区域赛初赛作品提交：2026-10-30 ~ **2027-01-15 18:00**
  - 区域赛评审：01-15 ~ 04-15；04-16 公布全国复赛名单
  - 全国复赛提交：04-17 ~ 04-19 18:00；04-20 ~ 04-29 评审；04-30 公布决赛名单
  - 决赛提交：05-01 ~ 05-18；决赛答辩：05-22 ~ 05-23
- **初赛只需交：项目计划书**（必须）；Beta 程序 + 源码、展示视频为可选。复赛需交：设计及创新性分析报告、技术研究报告、开发文档（含结构及开发环境）、UI prototype 截图、软硬件说明、HLD、共享数据样例、数据流转说明、测试文档（含运行时数据流量与性能分析）、Beta 程序 + 源码、展示视频；决赛另加答辩 PPT。
- **评分**：
  - 初赛：创新性 40（题材15/方案15/体验10）+ 应用价值 20 + 软件技术 25（架构5/复杂度7/深度7/性能6）+ 工程质量 15（过程7/质量8）
  - 复赛及全国：创新 20 + 应用价值 30 + 软件技术 30（架构10/复杂度7/深度7/性能6）+ 工程质量 20（过程10/质量10）
- **规则**：匿名评审，**文档/材料不得出现学校、姓名、指导教师**；每队 ≤6 人（队长 1 + 队员 ≤3 + 指导教师 ≤2），每人限一队；无报名费；作品需原创且未参加过其他国家级比赛。

## 2. 甲方（中间人「梦延」）最终商定的要求

按与甲方/中间人的对话记录整理：

1. 核心价值：学生拍纸质试卷/手写笔记 → 识别文字 → 总结知识点 → 错题归因/学情。原话：「主要就是一个识别文字啥的，然后总结知识点」。
2. **OCR 用现成的（百度等），不自己准备数据集训练**；采用「图像矫正 + OCR + 大模型」多层识别保证准确性；「太丑的字认不出没关系，正常字能识别就行」。
3. 知识库**先只做主要学科**（编程、数电、模电、大物等），不可能覆盖所有学科；题目→知识点映射也先在小范围学科内做。资料可从知网/百度/维普等找。
4. **OCR 文字识别必须保留**。
5. **图形验证码 + 短信验证码，手机要能真正收到验证码，且需要部署**（不能只是数据库/日志模拟）——用户后加的硬要求。
6. **项目计划书用 LaTeX 写**，对照赛题与对面要求。
7. 做完后多轮查 bug 修完，**上传远程仓库**。
8. 报价背景：最初预算是 **3000 元**；范围后来明显扩大，对外文档不要写价格。
9. **前端有另一个 AI 在同步改**（Tailwind v4 + Inspira UI、深色看板 6 屏转盘等）。改后端时不要动前端；提交前先看 `git status`，不要 `git add -A` 吞掉别人未提交的工作。

## 3. 仓库与运行环境

- **仓库**：`https://github.com/MuQiuri3721/2026ocrstudy`（私有，`main`；remote `ssh://git@ssh.github.com:443/MuQiuri3721/2026ocrstudy.git`，需 SSH key）。当前 HEAD 以 `git log -1 origin/main` 为准（写本文时是 `2f62e31`，之后另一 AI 已推进到 `cadc25a` 等）。
- **工作目录**：`C:\Users\Cypress\2026ocrstudy\ocrstudy`（Windows）。
- **三端启动**：
  - 后端：`cd backend`；`mvn -DskipTests package`；`java -jar target/zhiyue-backend-0.1.0.jar --spring.profiles.active=demo`（8080）。demo 用 **H2 内存库**，每次重启重建种子数据（任务 1–4 会重置）。
  - AI 微服务：用 `C:\Users\Cypress\2026ocrstudy\run_ai.py` 启动（`ocrstudy\ai-service\.venv`，`INLINE_EXEC_MODE=true`，`OCR_PROVIDER=rapidocr`，8000）。
  - 前端：`cd frontend`；`npm run dev -- --port 5173`；**Vite 只绑 `::1`，必须用 http://localhost:5173**（不要用 127.0.0.1）。
- **登录**：`demo / demo1234`。不要打开「离线演示模式」（会绕过真实后端）。
- **环境坑**：
  - 本机 `NO_PROXY` 含 `[::1]`，httpx 会抛 `InvalidURL` —— 代码里已统一 `trust_env=False`；手工脚本运行前先 `Remove-Item Env:NO_PROXY`。
  - Maven：`C:\mavn\apache-maven-3.9.14\bin\mvn.cmd`；`JAVA_HOME=C:\Program Files\Java\jdk-17`。
  - LaTeX：MiKTeX 的 `xelatex`；先设 `MIKTEX_AUTOINSTALL=no`，否则缺包会挂起。
  - 后端 Tomcat 临时目录：需要 `JAVA_TOOL_OPTIONS=-Djava.io.tmpdir=...\backend\target\tmp`。
- **密钥**：`ocrstudy\.env`（不提交），含 `INTERNAL_SIGN_SECRET`、DashScope Key（qwen-plus / qwen-vl-ocr）、阿里云短信 AccessKey 等。

## 4. 当前能力与不变量

- **知识包**：30 个学科 / **4556 个知识点** / 4 万余张卡片；较原 24 个新增：数字电子技术、模拟电子技术、大学物理、高等数学、线性代数、程序设计（C）。学科码注意 `programming`（不是 `program_design`）、`digital_circuit`、`analog_circuit`、`college_physics`、`college_math`、`linear_algebra`、`cs_408`、`math_high` 等；注册表 `data/knowledge/subjects/registry.json`。
- **解析双档**：快档（OpenCV 预处理 + RapidOCR + 启发式切题；合成卷 P50≈1.06s）；精档 `parseMode=precise`（MinerU 独立 venv `mineru2-venv`，任何异常自动回落快档；单页 60–180s）。
- **切题**：题号序列切分 + 左侧 16% 窄条 2× OCR 补小字号题号（仅题号断号时触发）；红笔标记准确率 97.73%；作答识别 67.6%；真实手写中文 CASIA 92.9%、公式 CROHME 49.6%（弱项）。
- **结果/分析**：结论回原卷 bbox 高亮；可校准预测（90% 置信区间 + ECE）；what-if 先修沙盘；90 天热力图；多卷成长对比（AI 评语后台异步，首次 `coachPending=true`，十几秒后缓存替换为 `model=qwen-plus`）；提示词分层 Triage T0–T4。
- **注册**：图形验证码（easy-captcha）+ 短信验证码（阿里云 dypns 短信认证服务，签名「恒创联众」、模板 `100001`，需带 `${min}` 参数）；本地也支持 `log` 提供方在日志回显验证码。
- **2026-12-14 后端改动**：掌握度按试卷批改写回（correct 0.9 / half 0.45 / wrong 0.2 / none 跳过，`mastery_snapshot` 去重）；`fullScore` 从题干「本小题 15 分」抽取；`none` 不计入正确率；删除任务级联 + 重跑按 `qid` 对账；三张表唯一键 + 撞键走更新；`TaskGuard` 失败自动重试 3 次（2 分钟间隔，demo 已开）；慢 SQL（>300ms WARN）+ Actuator metrics；多卷对比指纹缓存（8.4s→11ms）；AI 故障消息脱敏。
- **测试**：后端 `mvn test` 122 通过（1 skip）；AI `pytest` 164 通过；前端 vitest 32 通过；`tools/e2e_live.py` 11/11 PASS。
- **文档**：`docs/HANDOFF_AI_WORKLOG.md`（工作记录）；`docs/plan/project-plan.tex` 与 `知阅启思-项目计划书.pdf`（10 页，初赛材料）；`docs/BENCHMARK_*.md`；`docs/PROFILE_METHODOLOGY.md`；`docs/SMS_SETUP.md`；`docs/PRECISE_PARSE_MINERU.md`；`docs/FINAL_ACCEPTANCE_REPORT.md`。

## 5. 已知问题

1. 双栏压力合成卷 `P10_stress_combo.png` 被误判单栏（只出 3 题）；标准双栏 `P02_double_standard.png` 6/6 正常。
2. 真卷仍有少量题号漏检：`R03` 缺 Q6、`R04` 把作文题判成 Q10（噪声）。
3. `data/samples/papers/real_exams/` 6 页真卷合计 31 题（`real_0.jpg` 从 0 题提升到 9 题）。
4. 多卷对比缓存是 JVM 内 `ConcurrentHashMap`，多实例部署需换 Redis。
5. `FAILED` 任务在 AI 恢复后 2 分钟内自动重试；超过 3 次进 `task_dead_letter`。
6. 前端在活跃改动中（另一 AI）；后端改动前先 `git status`。
7. 匿名要求：提交材料中不要出现学校、姓名、指导教师。

## 6. 最近提交（供查）

`2f62e31` 前端 Tailwind/Inspira；`8e65671` 异步 AI 评语；`9733063` 幂等唯一键 + 画像文档；`cc577fc` demo 开启 TaskGuard；`4ec51b1` 自动重试 + 慢 SQL + Actuator；`713cc78` 掌握度写回/分值/级联；`fe7f369` 对比缓存；`a38ad86` 索引 + AI 脱敏；`ab44efa` P2 决策文档。

## 7. 给你的第一件事

1. 先读 `docs/HANDOFF_AI_WORKLOG.md` 与 `docs/FINAL_ACCEPTANCE_REPORT.md`，再 `git log --oneline -15`。
2. 跑 `mvn test` / `pytest` / `tools/e2e_live.py` 确认三端基线。
3. 初赛截止 2027-01-15；当前优先保证「能跑、能演示」，再补复赛材料；**不要擅自换技术栈，也不要把 torch 加进主线镜像**（承诺 8GB 单机、主线零 PyTorch）。
