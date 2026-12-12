# 精档解析：MinerU 接入说明

## 为什么要接 MinerU

快档走 RapidOCR，够快但只有「文字 + 框」，没有版面语义：公式被读成 `x^2-4x+3` 这种平文本，
双栏页的行序靠行距聚类猜，表格直接塌成一行。

MinerU（2.x pipeline 后端）补的正是这三块：

| 快档 RapidOCR | 精档 MinerU pipeline |
|---|---|
| 文字 + 四点框 | 版面区块（标题/正文/表格/公式/图）|
| 公式 = 普通文本 | 公式 → LaTeX |
| 表格塌成一行 | 表格结构化 |
| 行序靠启发式 | 阅读顺序由版面模型给 |

## 接入方式

- MinerU 装在**独立虚拟环境**（本机示例 `E:\tools\mineru2-venv`；torch CPU 版依赖很重，
  不能污染 ai-service 的 venv）。
- 主服务通过**子进程**调用它：`ai-service/app/pipelines/mineru_adapter.py`
  把页面图像写成 PNG → `mineru -p <page.png> -o <out> -b pipeline` → 读 `*_middle.json`
  → 转成流程内部的 `OcrBlock`（文字 + 行框 + 置信度），后面切题、检索、归因全部复用。
- 进程间只传 PNG/JSON，主服务不 import torch。

## 安装（新机器）

PyPI 上 `mineru` 4.x 已变成另一个「个人文档中心」产品，CLI 参数不兼容；必须锁定 2.x，
本项目在 2.7.6 上完成真实样页验证：

```powershell
py -3.11 -m venv E:\tools\mineru2-venv
E:\tools\mineru2-venv\Scripts\python.exe -m pip install "mineru[core]==2.7.6"

# 下载 pipeline 模型（约 1.2 GB，国内走 ModelScope）
$env:MINERU_MODEL_SOURCE='modelscope'
E:\tools\mineru2-venv\Scripts\mineru-models-download.exe -s modelscope -m pipeline

# 让主服务找到它（用户级环境变量，重开终端生效）
[Environment]::SetEnvironmentVariable('MINERU_EXE','E:\tools\mineru2-venv\Scripts\mineru.exe','User')
```

- 模型下载后会在 `~/mineru.json` 写入 `models-dir`；适配器运行时把 `MODELSCOPE_CACHE` 指到仓库
  `data/.cache/mineru`（已 gitignore），两处缓存均可用。
- 实测占用：venv 约 2.0 GB；pipeline 模型与缓存约 3.3 GB；样页 P01 首轮解析约 100 秒（含模型加载），
  输出 9 个文本块，`provider=mineru`。
- 关闭：`$env:MINERU_ENABLED='0'`；或 exe 不存在时自动回退「OCR + VLM 精读」。

### 必须显式指定的环境

Windows 上 ultralytics 会往 `%APPDATA%\Ultralytics` 写 `settings.yaml`，模型默认落 `~/.cache`。
适配器已在子进程里强制：

```text
YOLO_CONFIG_DIR = <cache>/ultralytics
HF_HOME         = <cache>/hf
MODELSCOPE_CACHE= <cache>/modelscope
MINERU_MODEL_SOURCE=modelscope   # 国内直连，首次运行自动下载约 1.2 GB 模型
```

## 精档的两种形态

`parseMode=precise` 的语义是「尽最大努力读懂」：

1. **MinerU 可用**（默认，`MINERU_ENABLED=1`）：MinerU 出版面与公式 → 切题 → 再对这 10 个题的框
   做一次 VLM 复核，VLM 文本更长时采用。
2. **MinerU 不可用**：直接走「RapidOCR 切题 + VLM 逐题精读」，这是原来的精档。

任一步失败都只 `logger.warning` 并回退普通 OCR，不会把整单打挂。

## 实测（同一份 2 页 PDF，`math_high`，CPU）

| 模式 | 耗时 | 题数 | 平均题干字数 | 带 LaTeX 的题 |
|---|---|---|---|---|
| 快档 RapidOCR | 57.4 s | 10 | 33.9 | 0 |
| 精档（VLM 精读） | 65.3 s | 10 | 69.2 | 7 |
| 精档（MinerU + VLM，逐页起进程） | 176.2 s | 9 | 79.8 | 6 |
| **精档（MinerU 多页批量 + VLM）** | **118.3 s** | 9 | 79.8 | 6 |

MinerU 的模型加载约 60 s，所以多页必须一次性进同一个进程（`MineruAdapter.parse_many()`，
orchestrator 里预处理也就地复用），否则每页都要重付一次加载成本——批量前后差 58 s。

结论要诚实写：MinerU 这条线**更慢**，收益是版面语义更完整、公式进 LaTeX；但在这份合成卷面上，
它的公式模型会输出 `x \wedge 2` 这类瑕疵，VLM 复核能把已切好的题修回来，修不了跨题的合并
（9 题 vs 10 题）。所以：

- **演示与比赛视频用 VLM 精读**（65 s，观感最好）；
- **要讲「版面重构 + 公式识别」的故事时切 MinerU**，并在答辩里承认它的成本。

## 开关

```powershell
$env:MINERU_ENABLED = "0"   # 关掉 MinerU，精档退回 VLM 精读
$env:MINERU_EXE     = "E:\tools\mineru2-venv\Scripts\mineru.exe"   # 换成你的实际安装路径
$env:MINERU_TIMEOUT_SEC = "600"
```

前端「解析档位」下拉不变：快档 / 精档。档位只决定走哪条链路，不暴露具体引擎。
