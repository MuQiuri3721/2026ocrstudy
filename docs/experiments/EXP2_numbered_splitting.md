# 实验 2：按「题号序列」切题

## 背景

实验 1（`EXP1_real_page.md`）发现：真实试卷里带题号的文本行太少，行距切分把整页当成一题，
甚至一度切出 0 题。根因不是模型，而是判据——**题号本身就是断点**，再叠一层行距确认就会失败。

## 做法

`ai-service/app/pipelines/structure.py` 新增 `_numbered_segments()`：

1. 取所有"以题号开头"的行（`question_number()` 已锚定行首）；
2. 要求 `x1 <= 18% 页宽`，排除正文里的 `3.2`、`5.1` 这类小节号；
3. 题号必须严格递增，且跳跃不超过 6（缺号容忍）；
4. 相邻题号之间的所有行归入同一题；首段保留页眉，交给原有 preamble 逻辑剥离。

在 `group_into_questions()` 里作为**优先路径**：序列切出 ≥2 段就用它，否则回退到原来的行距聚类。

## 结果（同一批真卷，同一 OCR）

| 页面 | 改前 | 改后 | 说明 |
|---|---|---|---|
| `real_0.jpg`（高三数学，满页手写） | **0** | **6** | Q2/Q3/Q4/Q6/Q8/Q9，Q5/Q7 题号被 OCR 吞掉 |
| `R01_gaozhong_jieda.png` | 2 | 2 | 本来就对（Q16/Q17） |
| `R02_chuzhong_jihe.png` | 1 | **3** | Q25/Q26/Q27 |
| `R03_univ_gaoshu.png` | 2 | **5** | 填空 1–5（第 6 题题号缺失） |
| `R04_xiaoxue_yuwen.png` | 1 | **4** | Q1/Q3/Q5/Q10 |
| `R05_chuzhong_tianxuan.png` | 1 | **7** | Q11–Q14、Q16–Q18（Q15 落在 Q14 框内） |

合成基线无回归：`data/benchmark/results.json` 题号 F1 1.0、红笔 97.73%、字符召回 99.19%，
P50 从 1.70s 降到 1.13s。

## 仍未解决

- **题号在 OCR 层就丢了**（Q5/Q7/Q15）：需要专门的"小字号数字检测"，或在 OCR 前对左侧栏做一次放大。
- R04 的 `Q10` 是作文题标题被误识别，属于个别噪声。
- 双栏页尚未验证（现有真卷都是单栏）。

## 复现

```bash
python tools/evaluate_real_pages.py
```
结果写到 `docs/experiments/real_pages_summary.json` 与 `{stem}_boxes.png`。
