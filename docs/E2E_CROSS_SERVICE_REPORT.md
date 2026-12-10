# 跨语言双向 HMAC 闭环联调报告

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
python ai-service/scripts/e2e_cross_service.py --mode inline
```
