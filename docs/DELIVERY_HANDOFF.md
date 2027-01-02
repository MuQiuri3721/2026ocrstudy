# 知阅启思 · 交付交接说明

> 更新日期：2027-01-02。本文是当前版本的交付入口；历史过程与专项证据见文末索引。

## 1. 当前交付状态

| 项目 | 状态 |
|---|---|
| 公网入口 | <https://zhiyue.dreamlast.cn>（HTTPS，HTTP 自动跳转） |
| 部署方式 | 单台 2 核 4 GB OpenCloudOS 9 云服务器；systemd 管理后端、AI 服务、Celery Worker；Nginx 反向代理 |
| 数据层 | MySQL / MariaDB 业务库、Redis（验证码/频控/队列）、FAISS 学科索引文件；上传目录默认保留 30 天并定时清理 |
| 知识库 | 34 学科（11 门大学核心课 + 23 门 K-12 扩展）、4,649 知识点、41,048 张知识卡片、6,634 条先修依赖边 |
| 提交材料 | 初赛计划书定稿（22 页、9 图、11 表、三级可点击目录）+ 六份配套材料（01–06）均已按官方模板与匿名要求复查，PDF/Word 同源同步 |
| 演示与移动端 | 演示视频最终版、20 页青绿答辩 PPT 与 Android 签名包（`v1.0.6`，18.37 MB）已归集于 `01-第一阶段-区域赛初赛提交材料/`；`v1.0.5` 已落地 3D 无限球面知识星图 |

## 2. 近期全栈复测结果

- 前端：`npm run test` 18 个测试文件、71 项全部通过；`npm run build`（含 vue-tsc）通过。
- 后端：`mvn -B test` 174 项中 173 项通过、1 项外部短信探针条件跳过、0 失败。
- AI 服务：`pytest` 281 项全部通过，语句覆盖率 86.15%（门禁 85%）。
- 公网实测：`/api/health` 返回 `UP`；真实账号登录成功；浏览器真实登录巡检学情诊断看板、上传与解析、历史试卷台账、FSRS 今日复习、个人认知画像、双链知识库、AI 学科对话、试卷归因台 8 类页面，控制台与接口 0 报错。
- 公网接口冒烟：学科列表、任务列表/详情/题目/归因/变式/Markdown 导出、今日复习、掌握度总览/趋势/预测、画像总览、笔记、成长对比/热力图、Obsidian 预览与 Vault 导出、知识点与先修链、what-if 推演均返回 200。
- 提交材料：`tools/audit_preliminary_plan.py` 五道闸通过（`missing_facts=[]`、`blocking_issues=[]`）；六份材料 PDF/Word 已重建并完成匿名检查。

## 3. 运行与部署

### 本地演示（H2，零 MySQL/Redis）

```powershell
.\start_demo.ps1
```

### 本地生产（MySQL + Redis + Celery + 前端构建）

```powershell
.\start_prod.ps1
```

### 公网更新流程

1. 本机构建后端 JAR、前端 `dist`、AI 服务源码与知识索引。
2. 上传产物到服务器对应目录，重启后端、AI 服务、Celery Worker（systemd）。
3. 验证 `/api/health`、真实登录、核心页面与任务详情；确认 Nginx 配置未影响服务器上其他项目（80 端口仍归其他项目，本项目仅使用 `zhiyue.dreamlast.cn` 子域名）。
4. 数据库变更前先备份；上传文件与密钥不入库、不写进提交材料。

## 4. 当前边界与后续事项

**已有证据**：自动化回归、合成基准、公网页面/接口巡检、真实手写样卷异步闭环（历史记录）、越权矩阵、故障恢复演练、备份恢复演练。

**仍待补充**：

1. 真实同学访谈/问卷/长期试用反馈（赛题通用要求“真实验证”的当前最大缺口）。
2. 真实手机短信收码全链路；当前短信探针在缺少外部条件时条件跳过。
3. 多机型 Android 真机兼容性矩阵与 OPPO 互联开放能力对接（`v1.0.6` 已完成实机签名 APK 打包）。
4. 多字迹、斜拍、长解答复杂真卷样本与手写召回基线。
5. Anki 桌面/移动客户端实际导入记录。
6. 写队列高并发压测与多实例缓存改造（当前为单机部署）。

## 5. 安全与合规注意

- 不提交 `.env`、真实密钥、服务器登录凭据、个人账号密码。
- 提交材料不得出现学校名称、成员姓名、指导教师、个人域名或本地用户路径；PDF/Word 生成后需再次检查元数据与图片描述属性。
- 公网服务器部署不得修改或重启服务器上其他项目（尤其 80 端口项目）的配置与进程。
- 上传文件只保留 30 天，清理任务由 `StorageTtlGuard` 执行；不要把它写成“未实现”。

## 6. 文档索引

- 提交材料与构建：[SUBMISSION_GUIDE.md](SUBMISSION_GUIDE.md)
- 逐份复查报告：[SUBMISSION_REVIEW_20261227.md](SUBMISSION_REVIEW_20261227.md)
- 演示与口播稿：[DEMO_SCRIPT.md](DEMO_SCRIPT.md)、根目录 `知阅启思-演示视频口播稿-5分钟.md/.docx`
- 答辩问答：[TECHNICAL_DEFENSE_QA.md](TECHNICAL_DEFENSE_QA.md)
- 发布检查：[RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md)
- 一键演示：[ONE_CLICK_DEMO_GUIDE.md](ONE_CLICK_DEMO_GUIDE.md)
- 评测与专项证据：`EVAL_REPORT.md`、`SEMANTIC_EVAL_REPORT.md`、`BENCHMARK_*.md`、`E2E_*.md`、`QA_THREE_ROUNDS_20261221.md`、`PROJECT_FIX_VERIFICATION_20261222.md`、`HANDOFF_AI_WORKLOG.md`（均为历史记录，口径以本文与提交材料为准）
- 文档总索引：[DOC_INDEX.md](DOC_INDEX.md)
