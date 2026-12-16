# 知阅启思 · 交付说明与后续事项

> 更新于 2026-12-16。本文是「当前真实状态」的单一入口：怎么起、现在能做什么、指标多少、还剩什么。
> 历史过程见 `docs/HANDOFF_AI_WORKLOG.md`；给下一个 AI 的提示词见 `docs/HANDOFF_PROMPT.md`。

## 1. 当前状态

- 仓库：`https://github.com/MuQiuri3721/2026ocrstudy`（`main`），本文对应提交见 `git log -1`。
- 三端均可运行：后端 8080（demo profile，H2 文件库）、AI 服务 8000（`INLINE_EXEC_MODE=true`）、前端 5173。
- 自检基线：后端 148 通过（1 跳过）、AI 217 通过（覆盖率 ~86%）、前端 32 通过 + `npm run build` 通过、接口冒烟 15 项全通。

## 2. 本机启动

```powershell
# 1) 后端（在 zhiyue-qisi/backend）
mvn -B "-Djacoco.skip=true" "-DskipTests" package
$env:AI_SERVICE_BASE_URL='http://localhost:8000'
java -jar target\zhiyue-backend-0.1.0.jar --spring.profiles.active=demo --server.port=8080

# 2) AI 服务（在 zhiyue-qisi/ai-service）
$env:INLINE_EXEC_MODE='true'
$env:DATA_DIR='<repo>\zhiyue-qisi\backend\data\demo'
$env:INTERNAL_SIGN_SECRET='<与根 .env 一致>'
$env:PYTHONIOENCODING='utf-8'
& '.\.venv\Scripts\python.exe' -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# 3) 前端（在 zhiyue-qisi/frontend）
npm run dev -- --port 5173
```

- 演示账号：`muqiuri / 12345678`（学情数据最全）、`demo / demo1234`（种子 4 任务）、`qa_high_01 / demo1234`（空态）。
- 数据库：`backend/data/demo/h2/zhiyue`（文件型 H2，删除该目录即重置；种子在 `deploy/seed_*.sql`）。
- 密钥：根 `zhiyue-qisi/.env`（JWT、内部签名、短信）与 `ai-service/.env`（OCR/VLM/LLM）。**不入库**。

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

## 6. 后续事项（交接清单，按业务价值排序）

1. **长解答仍会漏**：一题一次裁切 + 单次 JSON，4~5 行的多行解答会返回空（评测里 Q4 即此例）。方案：把作答区再切一块单独读，或让模型分段输出后拼接。
2. **bbox 偏松**：平均 IoU fast 0.06–0.23、precise 0.28–0.52，不影响题号匹配但前端高亮框偏大。方案：按文字行聚合收紧、或对精档返回的题干做行级回填。
3. **生产模式未实跑**：当前 demo/验收全部跑 `INLINE_EXEC_MODE=true`（进程内线程）。Redis + Celery 队列模式只有单测覆盖，`ai-service/app/workers/tasks.py` 覆盖率约 33%。上线前需在真实 Redis 下跑一轮端到端。
4. **短信未真发**：`SmsProbeTest` 长期 skip，阿里云短信只验证了签名与请求构造。赛前需用真实手机号跑一次。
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
- **内部签名**：Java ↔ Python 必须 `X-Timestamp` + `X-Sign = HMAC-SHA256(timestamp + "\n" + body)`，两侧密钥同源根 `.env`。

## 8. 演示数据说明

- 当前库内 10 条任务：`1001–1005` 种子（多学科）、`1006` P01 真卷、`1007` P02 双栏、`1009` P03 透视倾斜、`1011` 手写作答卷（精档）、`1012` 实拍解答题卷（PARTIAL，1 题归因证据不足）。
- 重置演示环境：停后端 → 删除 `backend/data/demo/h2/` → 重启，种子自动重建（上传文件仍在 `backend/data/demo/uploads`，可一并清空）。
