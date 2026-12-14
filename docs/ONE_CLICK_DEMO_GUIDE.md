# 知阅启思 · 1 分钟一键本地演示与录屏指南

> 本指南用于在答辩现场、个人电脑体验或录制竞赛演示视频时，以最快速度拉起「知阅启思」全栈实时后端环境（零 MySQL/Redis 依赖，使用内置 H2 内存演示库 + 完整多学科种子数据）。

> 本指南使用 **H2 内存演示库**（进程停止数据重置），适合答辩 / 录屏。需要 MySQL 持久化的生产模式请改用 `.\start_prod.ps1`（MySQL + Redis + Celery + 前端生产构建，详见 README「本地生产模式」一节）。

## 一、最快启动方式（Windows PowerShell 一键脚本）

在仓库根目录 `E:\kaifa\软件创新大赛\zhiyue-qisi` 打开 PowerShell，运行：

```powershell
.\start_demo.ps1
```

脚本会自动完成以下检查与拉起动作：
1. 检查 `backend\target\zhiyue-backend-0.1.0.jar`：不存在或 `src\main` 有源码比 JAR 新时，自动执行 `mvn -DskipTests package`，避免改完代码仍跑旧包；
2. 在独立窗口拉起 **SpringBoot 实时后端**（`--spring.profiles.active=demo`，端口 `8080`，内存限制 `256 MB`）；
3. 若检测到 `ai-service\.venv`，自动拉起 **FastAPI AI 服务**（`INLINE_EXEC_MODE=true`、`DATA_DIR` 自动指向 `backend\data\demo`，端口 `8000`；若配置了 `ai-service\.env` 的百炼密钥将自动启用真实 `qwen-vl-ocr` + `qwen-plus`，无密钥自动走本地离线 RapidOCR + 确定性降级）；
4. 若系统/用户环境变量里配置了 `MINERU_EXE`（或当前终端已设置），自动启用精档 MinerU；未检测到则精档自动回退 OCR + VLM 精读；
5. 在独立窗口拉起 **Vue 3 前端开发服务器**（端口 `5173`；缺少 `node_modules` 时先自动 `npm install`）；
6. 轮询等待后端与 AI 真正就绪（最长 90 秒）后再打开 `http://127.0.0.1:5173`，不再依赖固定 sleep。

> 若只需启动「Java 后端 + Vue 前端」（最轻 2 进程，全套演示功能均可用），可附加 `-SkipAi` 参数：
> ```powershell
> .\start_demo.ps1 -SkipAi
> ```
>
> 录屏或远程桌面场景不想自动弹浏览器时，可附加 `-NoBrowser`：
> ```powershell
> .\start_demo.ps1 -NoBrowser
> ```

## 二、演示账号与模式说明

- **实时后端模式（推荐答辩与录屏使用）**：
  - 打开 `http://127.0.0.1:5173/login`，确认未勾选「离线演示模式」
  - 账号：`demo` ｜ 密码：`demo1234`
  - 登录后侧边栏左下角显示绿色 **`实时后端 (/api)`**，内置高中数学、高中物理、计算机考研 408 多份完整演示试卷、先修图、变式题与 FSRS 复习队列；`/knowledge` 同步生成 117 篇双链笔记 / 617 条双链，并已存入 4 篇手写笔记作为「我的笔记」示例。
- **纯前端离线演示模式（无后端极端应急兜底）**：
  - 仅启动 `cd frontend; npm run dev`，在登录页点击「离线演示体验」，无需启动 Java/Python 也可完整展示 8 大视图与全部交互。

## 三、3 分钟录屏推荐动线（1440×900 100% 缩放最佳）

1. **`/dashboard`（学情诊断看板）**：切换左侧学科视角（高中数学 ↔ 高中物理 ↔ 408），下滑展示 **90 天学习贡献热力图** 与 **多份试卷横向成长对比曲线**。
2. **`/task/latest`（试卷归因台）**：拖动 **原图 / OpenCV 脱敏对比帘** → 点击错题 BBox → 点击 `[CHK-*]` 打开知识卡原文抽屉 → 切到 **「苏格拉底启发」** 发 1 轮思考（不剧透）→ 切到 **「变式微测」** 输入作答提交 **AI 批改**。
3. **`/profile`（个人画像与 Obsidian 第二大脑）**：展示五维雷达、3 卡 AI 评语、跨学科能力矩阵 → 勾选 Day 2 打卡 → 切换 Obsidian 工作室至 **「双链星图预演」** 点击节点 → 切至 **「双向同步与回流」** 执行本地增量同步并保存 1 条复盘批注 → 打开 **「AI 靶向微测验特训」** 或 **「纸质复习卷 / Anki」** 预览 A4 纸质卷并导出。
4. **`/knowledge`（双链知识库）**：展示 5 个目录分组与 117 篇笔记 → 点「知识星图」看 117 节点 / 487 条边的先修图谱 → 点「导入手写笔记」上传一张手写照片，识别完在源码视图改一处公式再「存入知识库」→ 点页头「我的笔记」查看刚存的那篇（公式已渲染）。
5. **`/review`（FSRS 今日复习）**：翻卡查看错因与引用，点击 `Good` / `Again` 展示间隔动态更新。

## 四、停止演示服务

直接关闭脚本弹出的两个/三个 PowerShell 子窗口，或执行：

```powershell
.\start_demo.ps1 -Stop
```

`-Stop` 会按 `.demo_pids.json` 结束 PowerShell 包装进程及其子进程（java/uvicorn/node），不会残留端口占用。
