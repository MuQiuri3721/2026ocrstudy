# EXP3 · 双栏页验证

## 结论

双栏在**产品链路**（预处理 → 版面 → 切题）上是通的；之前的「双栏失败」是直接把原图 OCR 丢给 `analyze_page`、跳过了透视/去噪与版面归一化造成的假阴性。

## 实测（走 /api/files → /api/tasks，subject=math_high，fast 档）

| 页面 | 版式 | 题数 | 题号 |
|---|---|---|---|
| `P02_double_standard.png` | 合成双栏（清晰） | 6 | Q1–Q6 |
| `P10_stress_combo.png` | 合成双栏 + 拍照畸变 + 阴影 + 红笔 | 6 | Q1–Q6 |

对照：不经预处理直接 `analyze_page(raw_lines)`，`P10` 只切出 3 题（Q4–Q6），左侧栏整体丢失。说明**预处理不是可选项**，它是双栏可用的前提。

## 仍缺

- 真实双层扫描件（非合成）尚未入库，P02/P10 都是模板合成的双栏。
- 双栏 + 跨栏长题（一道题跨两栏）未覆盖，当前逻辑会把两栏当独立题目组。

## 复现

```bash
python - <<'PY'
import httpx, time
c = httpx.Client(base_url="http://127.0.0.1:8080", timeout=90, trust_env=False)
tok = c.post("/api/auth/login", json={"username":"demo","password":"demo1234"}).json()["data"]["token"]
h = {"Authorization": f"Bearer {tok}"}
# 上传 + 建任务 + 轮询，见 tools/e2e_live.py
PY
```
