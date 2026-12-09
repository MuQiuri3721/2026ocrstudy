# 跨语言双向 HMAC 闭环联调报告

- 执行时间：2026-12-10T02:17:28
- 结论：PASS
- Python：`INLINE_EXEC_MODE=true`，无 Redis 依赖
- Java：`demo` profile，H2 内存库 + 种子数据
- 签名算法：HMAC-SHA256(timestamp + `\n` + raw_body)

| 步骤 | 结果 | 说明 |
|---|---|---|
| Python FastAPI 启动（INLINE_EXEC_MODE） | PASS | port=18000 |
| SpringBoot demo 启动 | PASS | port=18080 |
| 登录 demo 获取 JWT | PASS | username=demo |
| 上传含伪造 EXIF 标记的 PNG | PASS | fileId=3 |
| 落盘后 EXIF 已剥离且仍为 PNG | PASS | backend\data\demo\uploads\2026-12\9e99cc6a9b684c4fa6d869db35d92840.png size=4583 |
| Java 创建任务并 HMAC 投递 FastAPI | PASS | taskNo=T20261210021758373 |
| Python 回调推动 Java 状态到终态 | PASS | status=SUCCEEDED |
| FastAPI 侧任务状态一致 | PASS | status=SUCCEEDED |
| 拉取整卷分析 | PASS | http=200 |
| 导出 Markdown | PASS | bytes=202 |

## 复现命令

```powershell
python ai-service/scripts/e2e_cross_service.py
```
