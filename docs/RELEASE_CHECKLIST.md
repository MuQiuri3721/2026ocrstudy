# 知阅启思 · 发布检查清单

> 更新日期：2026-12-27。适用于本地封版、公网更新与提交前检查。

## 1. 代码与依赖

- [ ] `git status` 无意外未跟踪的密钥、上传文件、日志或缓存产物。
- [ ] `.env` / `ai-service/.env` 未入库；`.env.example` 只保留占位符。
- [ ] `JWT_SECRET`、`INTERNAL_SIGN_SECRET` 为随机值，未使用 demo/dev 默认值。
- [ ] 前端依赖安装完成，`package-lock.json` 已更新。
- [ ] AI 服务虚拟环境包含 `requirements.txt` 与 `requirements-ml.txt` 所需依赖（FAISS、onnxruntime、pypdfium2、tokenizers 等）。

## 2. 构建与自动化测试

```powershell
# 前端
cd frontend
npm run test
npm run build

# 后端
cd backend
mvn -B test "-Djacoco.skip=true"
mvn -B "-DskipTests" package

# AI 服务
cd ai-service
.\.venv\Scripts\python.exe -m pytest tests -q
```

当前基线（2026-12-27）：

- 前端：18 个测试文件、71 项通过；构建与类型检查通过。
- 后端：173 项中 172 通过、1 项外部短信探针条件跳过、0 失败。
- AI：281 项通过，语句覆盖率 86.15%（门禁 85%）。

## 3. 数据与索引

- [ ] `data/knowledge/subjects/registry.json` 为 34 学科、4,649 知识点、41,048 卡片、6,634 先修边。
- [ ] 34 个学科分片索引 `faiss.index` / `vectors.npy` 均存在（索引文件不入库，部署时单独上传）。
- [ ] 需要重建索引时：`python scripts/build_index.py --multi-subject`（在 `ai-service` 目录，使用 `.venv`）。
- [ ] MySQL 初始化 SQL 顶部含 `SET NAMES utf8mb4`，导入时指定 `--default-character-set=utf8mb4`。
- [ ] 上传目录与临时文件由 `StorageTtlGuard` 按 30 天 TTL 清理。

## 4. 本地启动验证

```powershell
.\start_demo.ps1     # H2 演示模式
.\start_prod.ps1     # MySQL + Redis + Celery + 前端生产构建
```

- [ ] 后端 `/api/health` 返回 `UP`。
- [ ] AI 服务 `/health` 返回正常（公网经后端代理检查）。
- [ ] 前端可打开登录页，真实账号登录成功。
- [ ] 上传/历史/归因台/复习/知识库/画像/对话页面无空白与控制台错误。

## 5. 公网部署检查

- [ ] 只更新本项目对应目录与 systemd 服务，不影响服务器上其他项目（80 端口项目保持原状）。
- [ ] 重启后端、AI 服务、Celery Worker 后确认进程与端口正常。
- [ ] Nginx 配置仅新增/修改 `zhiyue.dreamlast.cn` 站点，证书自动续期正常。
- [ ] 公网 `/api/health`、真实登录、核心页面与任务详情通过。
- [ ] CORS 白名单包含 `https://zhiyue.dreamlast.cn`。
- [ ] 备份数据库与上传目录后再做结构变更。

## 6. 提交材料检查

- [ ] 初赛主稿 `docs/preliminary/知阅启思-初赛项目计划书.pdf` 与 Word/MD 同步；`python tools/audit_preliminary_plan.py` 五道闸通过。
- [ ] 六份材料 `docs/submission/01`–`06` 的 PDF/Word 已重新生成；`python tools/sync_office.py --words` 完成同步。
- [ ] 全文无学校、姓名、指导教师、个人域名、账号密码、本地用户路径（含 Word 图片描述属性）。
- [ ] 统计口径一致：34 学科、4,649 知识点、41,048 卡片、6,634 先修边；71/172/281、86.15%。
- [ ] 按官方模板核对章节：项目计划书、设计及创新性分析报告、技术研究报告、项目开发文档、项目测试文档、AI 辅助编程交互记录均含「文档修订历史」与模板要求的章节。
- [ ] 视频/口播稿不夸大验证范围；真实用户试用、Android 真机、真实短信收码等未完成项如实说明。

## 7. 当前待补事项

1. 真实同学访谈、问卷与长期试用反馈。
2. 真实手机短信收码全链路。
3. Android APK 打包、真机相机采集与弱网重连验收。
4. 多字迹/斜拍/长解答样本与手写召回基线。
5. Anki 桌面/移动客户端实际导入记录。
6. 写队列高并发压测与多实例缓存改造。
