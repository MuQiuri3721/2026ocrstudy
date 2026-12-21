# 跨语言双向 HMAC 闭环联调报告

> 历史证据声明（2026-12-21）：保留正文原执行日期、环境、样本与结果；本文不是当前版本的验收结论或提交主稿。当前材料见 [提交指南](SUBMISSION_GUIDE.md)，修复与最新回归见 [本轮复查记录](PROJECT_FIX_VERIFICATION_20261222.md)。


- 执行时间：2026-12-10T09:16:38
- 结论：PASS
- 模式：INLINE_EXEC_MODE（无 Redis）
- Python：FastAPI 后台线程编排，任务经 HMAC 投递
- Java：`demo` profile，H2 内存库 + 种子数据
- 签名算法：HMAC-SHA256(timestamp + `\n` + raw_body)

| 步骤 | 结果 | 说明 |
|---|---|---|
| Python FastAPI 启动（INLINE_EXEC_MODE） | PASS | port=18000 |
| SpringBoot demo 启动 | PASS | port=18080 |
| 登录 demo 获取 JWT | PASS | username=demo |
| 上传含伪造 EXIF 标记的 PNG | PASS | fileId=3 |
| 落盘后 EXIF 已剥离且仍为 PNG | PASS | backend\data\demo\uploads\2026-12\742b31b26be74c04bc77081f954db374.png size=5473 |
| Java 创建任务并 HMAC 投递 FastAPI | PASS | taskNo=T20261210091650181 |
| Python 回调推动 Java 状态到终态 | PASS | status=SUCCEEDED |
| FastAPI 侧任务状态一致 | PASS | status=SUCCEEDED |
| 终态回调题目落库 | PASS | count=3 |
| 红笔批改回传 wrong/correct/half | PASS | marks={'Q1': 'wrong', 'Q2': 'correct', 'Q3': 'half'} |
| 错题自动入复习队列 | PASS | before=2 after=4 |
| 手动一键入队幂等 | PASS | questionId=8 totalDue=5 |
| 归因与真实 chunk_code 引用落库 | PASS | items=3 cited=3 |
| 导出 Markdown 研学报告 >= 500 字节 | PASS | bytes=2996 |

## 复现命令

```powershell
python ai-service/scripts/e2e_cross_service.py --mode inline --subject math_high
```

## 学科闭环：physics_high（高中物理）

- 执行时间：2026-12-10T10:47:16
- 结论：PASS
- 模式：INLINE_EXEC_MODE（无 Redis）
- Python：FastAPI 后台线程编排，任务经 HMAC 投递
- Java：`demo` profile，H2 内存库 + 种子数据
- 学科分片：`data/knowledge/subjects/physics_high/`（知识点 177、卡片 1062）
- 签名算法：HMAC-SHA256(timestamp + `\n` + raw_body)

| 步骤 | 结果 | 说明 |
|---|---|---|
| Python FastAPI 启动（INLINE_EXEC_MODE） | PASS | port=18000 |
| SpringBoot demo 启动 | PASS | port=18080 |
| 登录 demo 获取 JWT | PASS | username=demo |
| 上传含伪造 EXIF 标记的 PNG | PASS | fileId=5 |
| 落盘后 EXIF 已剥离且仍为 PNG | PASS | backend\data\demo\uploads\2026-12\6c616f7d027047bdb1c252b30c118d06.png size=5473 |
| Java 创建 physics_high 任务并 HMAC 投递 FastAPI | PASS | taskNo=T20261210104726087 subject=physics_high |
| Python 回调推动 Java 状态到终态 | PASS | status=SUCCEEDED |
| FastAPI 侧任务状态一致 | PASS | status=SUCCEEDED |
| 终态回调题目落库 | PASS | count=3 |
| 红笔批改回传 wrong/correct/half | PASS | marks={'Q1': 'wrong', 'Q2': 'correct', 'Q3': 'half'} |
| 题目知识点严格属于 physics_high 学科分片 | PASS | kps=['cnp_h036', 'cnp_h050', 'cnp_h087'] |
| 错题自动入复习队列 | PASS | before=6 after=8 |
| 手动一键入队幂等 | PASS | questionId=14 totalDue=9 |
| 归因与真实 chunk_code 引用落库 | PASS | items=3 cited=3 |
| 引用 chunk_code 全部属于 physics_high 分片 | PASS | codes=['PHYSICS_HIGH-0216', 'PHYSICS_HIGH-0300', 'PHYSICS_HIGH-0518'] |
| 导出 Markdown 研学报告 >= 500 字节 | PASS | bytes=5060 subjectInReport=True |

### 复现命令

```powershell
python ai-service/scripts/e2e_cross_service.py --mode inline --subject physics_high
```

## 学科闭环：cs_408（计算机专业基础 408）

- 执行时间：2026-12-10T10:47:38
- 结论：PASS
- 模式：INLINE_EXEC_MODE（无 Redis）
- Python：FastAPI 后台线程编排，任务经 HMAC 投递
- Java：`demo` profile，H2 内存库 + 种子数据
- 学科分片：`data/knowledge/subjects/cs_408/`（知识点 96、卡片 576）
- 签名算法：HMAC-SHA256(timestamp + `\n` + raw_body)

| 步骤 | 结果 | 说明 |
|---|---|---|
| Python FastAPI 启动（INLINE_EXEC_MODE） | PASS | port=18000 |
| SpringBoot demo 启动 | PASS | port=18080 |
| 登录 demo 获取 JWT | PASS | username=demo |
| 上传含伪造 EXIF 标记的 PNG | PASS | fileId=5 |
| 落盘后 EXIF 已剥离且仍为 PNG | PASS | backend\data\demo\uploads\2026-12\dd1c960ad4224e3b8f86a77bbb4a6bc6.png size=5473 |
| Java 创建 cs_408 任务并 HMAC 投递 FastAPI | PASS | taskNo=T20261210104748905 subject=cs_408 |
| Python 回调推动 Java 状态到终态 | PASS | status=SUCCEEDED |
| FastAPI 侧任务状态一致 | PASS | status=SUCCEEDED |
| 终态回调题目落库 | PASS | count=3 |
| 红笔批改回传 wrong/correct/half | PASS | marks={'Q1': 'wrong', 'Q2': 'correct', 'Q3': 'half'} |
| 题目知识点严格属于 cs_408 学科分片 | PASS | kps=['CS408-DS-012', 'CS408-NET-013', 'CS408-OS-012'] |
| 错题自动入复习队列 | PASS | before=6 after=8 |
| 手动一键入队幂等 | PASS | questionId=14 totalDue=9 |
| 归因与真实 chunk_code 引用落库 | PASS | items=3 cited=3 |
| 引用 chunk_code 全部属于 cs_408 分片 | PASS | codes=['CS_408-0067', 'CS_408-0356', 'CS_408-0506'] |
| 导出 Markdown 研学报告 >= 500 字节 | PASS | bytes=4673 subjectInReport=True |

### 复现命令

```powershell
python ai-service/scripts/e2e_cross_service.py --mode inline --subject cs_408
```

## 学科闭环：math_high（高中数学）

- 执行时间：2026-12-10T13:16:27
- 结论：FAIL
- 模式：INLINE_EXEC_MODE（无 Redis）
- Python：FastAPI 后台线程编排，任务经 HMAC 投递
- Java：`demo` profile，H2 内存库 + 种子数据
- 学科分片：`data/knowledge/subjects/math_high/`（知识点 271、卡片 1626）
- 签名算法：HMAC-SHA256(timestamp + `\n` + raw_body)

| 步骤 | 结果 | 说明 |
|---|---|---|
| Python FastAPI 启动（INLINE_EXEC_MODE） | PASS | port=18000 |
| SpringBoot demo 启动 | PASS | port=18080 |
| 登录 demo 获取 JWT | PASS | username=demo |
| 上传含伪造 EXIF 标记的 PNG | PASS | fileId=5 |
| 落盘后 EXIF 已剥离且仍为 PNG | PASS | backend\data\demo\uploads\2026-12\461e0ed2522a4a0aa79f083ce61ae267.png size=5473 |
| Java 创建 math_high 任务并 HMAC 投递 FastAPI | PASS | taskNo=T20261210131638769 subject=math_high |
| Python 回调推动 Java 状态到终态 | PASS | status=SUCCEEDED |
| FastAPI 侧任务状态一致 | PASS | status=SUCCEEDED |
| 终态回调题目落库 | FAIL | count=0 |
| 红笔批改回传 wrong/correct/half | FAIL | marks={} |
| 题目知识点严格属于 math_high 学科分片 | FAIL | kps=[] |
| 错题自动入复习队列 | FAIL | before=6 after=6 |
| 手动一键入队幂等 | FAIL | no unqueued question |
| 归因与真实 chunk_code 引用落库 | FAIL | items=0 cited=0 |
| 引用 chunk_code 全部属于 math_high 分片 | FAIL | codes=[] |
| 导出 Markdown 研学报告 >= 500 字节 | FAIL | bytes=202 subjectInReport=True |

### 复现命令

```powershell
python ai-service/scripts/e2e_cross_service.py --mode inline --subject math_high
```

## 学科闭环：math_high（高中数学）

- 执行时间：2026-12-10T13:22:13
- 结论：PASS
- 模式：INLINE_EXEC_MODE（无 Redis）
- Python：FastAPI 后台线程编排，任务经 HMAC 投递
- Java：`demo` profile，H2 内存库 + 种子数据
- 学科分片：`data/knowledge/subjects/math_high/`（知识点 271、卡片 1626）
- 签名算法：HMAC-SHA256(timestamp + `\n` + raw_body)

| 步骤 | 结果 | 说明 |
|---|---|---|
| Python FastAPI 启动（INLINE_EXEC_MODE） | PASS | port=18000 |
| SpringBoot demo 启动 | PASS | port=18080 |
| 登录 demo 获取 JWT | PASS | username=demo |
| 上传含伪造 EXIF 标记的 PNG | PASS | fileId=5 |
| 落盘后 EXIF 已剥离且仍为 PNG | PASS | backend\data\demo\uploads\2026-12\db15f606b0154f30b0f1ced12ddcd5dd.png size=5473 |
| Java 创建 math_high 任务并 HMAC 投递 FastAPI | PASS | taskNo=T20261210132222840 subject=math_high |
| Python 回调推动 Java 状态到终态 | PASS | status=SUCCEEDED |
| FastAPI 侧任务状态一致 | PASS | status=SUCCEEDED |
| 终态回调题目落库 | PASS | count=3 |
| 红笔批改回传 wrong/correct/half | PASS | marks={'Q1': 'wrong', 'Q2': 'correct', 'Q3': 'half'} |
| 题目知识点严格属于 math_high 学科分片 | PASS | kps=['cnm_h225', 'cnm_h227', 'cnm_h250'] |
| 错题自动入复习队列 | PASS | before=6 after=8 |
| 手动一键入队幂等 | PASS | questionId=14 totalDue=9 |
| 归因与真实 chunk_code 引用落库 | PASS | items=3 cited=3 |
| 引用 chunk_code 全部属于 math_high 分片 | PASS | codes=['MATH_HIGH-1350', 'MATH_HIGH-1362', 'MATH_HIGH-1500'] |
| 导出 Markdown 研学报告 >= 500 字节 | PASS | bytes=3408 subjectInReport=True |

### 复现命令

```powershell
python ai-service/scripts/e2e_cross_service.py --mode inline --subject math_high
```
