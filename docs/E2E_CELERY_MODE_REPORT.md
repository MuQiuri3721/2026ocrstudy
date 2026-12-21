# 跨语言双向 HMAC 闭环联调报告

> 历史证据声明（2026-12-21）：保留正文原执行日期、环境、样本与结果；本文不是当前版本的验收结论或提交主稿。当前材料见 [提交指南](SUBMISSION_GUIDE.md)，修复与最新回归见 [本轮复查记录](PROJECT_FIX_VERIFICATION_20261222.md)。


- 执行时间：2026-12-10T03:48:26
- 结论：PASS
- 模式：Celery Worker（Redis 队列）
- Python：FastAPI + Celery，任务经 HMAC 投递
- Java：`demo` profile，H2 内存库 + 种子数据
- 签名算法：HMAC-SHA256(timestamp + `\n` + raw_body)

| 步骤 | 结果 | 说明 |
|---|---|---|
| Python FastAPI + Celery Worker 启动（Redis 队列） | PASS | api=18000 queue=vision,agent |
| SpringBoot demo 启动 | PASS | port=18080 |
| 登录 demo 获取 JWT | PASS | username=demo |
| 上传含伪造 EXIF 标记的 PNG | PASS | fileId=3 |
| 落盘后 EXIF 已剥离且仍为 PNG | PASS | backend\data\demo\uploads\2026-12\babe16e53a584230bd68cf3c957c6ab5.png size=5473 |
| Java 创建任务并 HMAC 投递 FastAPI | PASS | taskNo=T20261210034843162 |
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
python ai-service/scripts/e2e_cross_service.py --mode celery
```
