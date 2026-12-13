# 知阅启思 · AI 侧增量工作记录

> 本文只记录「在既有代码基础上我做了什么」，不重复原作者的架构设计与功能定义。
> 全部条目都有对应提交或可复现脚本，前端视觉部分不在本文范围（交由另一个 AI 处理）。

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

## 6. 学情与报告：把「做了但没接」的接上

- **可校准预测 + 反事实沙盘**：90% 区间、ECE 校准、`补哪三块能涨多少`，接入看板。
- **90 天热力图**（`StudyHeatmapCard`）：13 周 × 7 天，五级色阶。
- **多卷成长对比**（`ExamComparisonCard`）：正确率/掌握度/错误结构横向比对 + 考前冲刺清单。
- **结论回原卷**：归因卡片可跳回原卷对应题框高亮。
- **报告可读化**：新增 `JsonText`，把 `{"claim_id":"c1",...}` 渲染成 `c1 → CHK-0031、CHK-0032`，实测原始 JSON 片段 8 处 → **0 处**。

## 7. 安全与工程

- 关闭 Spring 默认安全用户（启动日志不再打印 `Using generated security password`）。
- CORS 改为可配置 `app.cors.allowed-origins`（默认 localhost + 192.168.* + 10.*），内网手机可访问。
- 客户端断开不再刷 100+ 行 ERROR 堆栈（处理 `AsyncRequestNotUsableException`）。
- 上传文件名 300 字符导致 500：新增 `safeName()` 截断。
- 测试环境隔离短信通道（`provider: log`），`mvn test` 不再打真实网关。
- 401 不再暴露 axios 原文，改为内联中文原因；令牌失效统一回登录页。

## 8. 验证体系（可复现）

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

## 9. 还没做的

- 前端视觉统一（本文不覆盖，交另一个 AI）。
- 双栏真卷只有 2 张，样本仍少。
- `R03` 第 6 题、`R04` 的 Q10（作文标题误判）。
- 真实手写公式识别仍弱（CROHME 字符召回 49.6%），中文手写行 92.9%。
