# 知阅启思 · 本地一键演示指南

> 更新日期：2026-12-27。用于答辩现场、个人体验或录屏时快速拉起本地演示环境。

## 1. 演示模式说明

- 默认使用 **H2 文件库 + 种子数据**（`--spring.profiles.active=demo`），不依赖 MySQL/Redis，重启不丢演示数据；删除 `backend/data/demo/h2` 目录可重置。
- 需要 MySQL 持久化与 Celery 队列时使用 `.\start_prod.ps1`，说明见 [README.md](../README.md)。
- 公网环境 <https://zhiyue.dreamlast.cn> 已部署，可直接演示；现场网络不稳时优先本地 demo。

## 2. 一键启动

在仓库根目录 `zhiyue-qisi/` 执行：

```powershell
.\start_demo.ps1
```

脚本会检测后端 JAR 与源码新旧、自动打包（如需要）、启动后端（8080）、AI 服务（8000）与前端（5173），并轮询健康检查。停止使用对应的停止脚本或按提示关闭。

手动启动：

```powershell
# 后端
cd backend
mvn -q spring-boot:run "-Dspring-boot.run.profiles=demo"

# 前端
cd frontend
npm run dev -- --port 5173
```

访问 `http://localhost:5173`；演示账号见团队内部交接，不写入仓库文档。

## 3. 演示前 5 分钟检查

1. 打开 `/api/health` 确认 `status=UP`。
2. 登录后确认首页/学情看板、历史台账、今日复习、双链知识库、个人画像、AI 学科对话有数据。
3. 提前打开一份已完成任务的归因台；如要演示上传，使用「一键载入当前学科演示卷」或提前解析好的样本。
4. 确认知识星图有节点；准备一篇带双链的笔记。
5. 关闭通知、书签栏与无关窗口；浏览器缩放 100%–125%。

## 4. 演示顺序（5 分钟）

详见 [DEMO_SCRIPT.md](DEMO_SCRIPT.md) 与根目录 `知阅启思-演示视频口播稿-5分钟.md`：

首页灯箱 → 登录/看板 → 上传与解析 → 试卷归因台 → 学情看板与提分沙盘 → 个人画像 → FSRS 复习与变式 → 双链知识库与 AI 对话 → 架构与实测 → 收尾。

## 5. 常见问题

| 现象 | 处理 |
|---|---|
| 前端接口 404/连接失败 | 确认后端 8080 已启动；Vite 代理是否指向本机 8080 |
| 任务卡在 `GENERATING` | 本地非 Docker 运行时检查 `JAVA_CALLBACK_URL` 是否为本机回环地址 |
| AI 服务找不到上传文件 | 检查 `DATA_DIR` 是否指向 `backend/data/demo`（demo）或 `backend/data`（生产） |
| 检索报分片/索引不存在 | 确认 `data/knowledge/subjects/*/index/` 下索引文件已上传或重建 |
| 页面空白/报错 | 查看浏览器控制台与后端日志；先访问 `/api/health` 排查服务状态 |
| 需要重置演示数据 | 停止服务后删除 `backend/data/demo/h2`，重新启动会自动写入种子 |
