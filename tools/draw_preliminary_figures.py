"""Generate Math-Modeling / Nature-grade vector PDF + 300-DPI PNG figures for the preliminary plan.

Follows mathmodel-visualization + nature-figure + matplotlib print-margin conventions:
- Vector PDF primary (pdf.fonttype = 42) for XeLaTeX + 300-DPI PNG paired for Word DOCX.
- Unified Nature/CUMCM academic palette + B&W-print safe hatch/marker/linestyle encodings.
- Minimalist spines (top/right off), outward ticks, STIX math font, explicit units & sample sizes (n).
"""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch, Rectangle, Circle
from matplotlib import font_manager
import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FIG_DIR = ROOT / "docs" / "preliminary" / "figures"
FIG_DIR.mkdir(parents=True, exist_ok=True)
SHOT_DIR = ROOT / ".cache" / "fig4_new_shots"

for fp in [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\simsun.ttc",
]:
    if Path(fp).exists():
        font_manager.fontManager.addfont(fp)

# === Publication-grade Math-Modeling / Nature rcParams ===
plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Microsoft YaHei", "SimHei", "DejaVu Sans"],
    "mathtext.fontset": "stix",
    "axes.unicode_minus": False,
    "pdf.fonttype": 42,
    "svg.fonttype": "none",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.linewidth": 0.85,
    "xtick.direction": "out",
    "ytick.direction": "out",
    "xtick.major.width": 0.8,
    "ytick.major.width": 0.8,
    "xtick.major.size": 3.5,
    "ytick.major.size": 3.5,
    "legend.frameon": False,
    "savefig.dpi": 300,
})

# === Unified Nature/Academic Palette (Semantic & Grayscale-Distinct) ===
NAVY = "#0F4D92"       # Hero / proposed method (Nature blue_main)
STEEL = "#3775BA"      # Secondary blue (Nature blue_secondary)
NAVY_SOFT = "#EAF1F9"
TEAL = "#2A8C82"       # Positive / verified / closed
TEAL_SOFT = "#E8F4F2"
CRIMSON = "#B64342"    # Baseline / alert / violation (Nature red_strong)
CRIMSON_SOFT = "#FAEDED"
INK = "#1E242B"
SLATE = "#4D5766"
MUTED = "#767F8D"
RULE = "#9AA4B2"
GRID = "#DCE2EA"
LIGHT_BG = "#F6F8FB"
WHITE = "#FFFFFF"

W_IN = 15.2 / 2.54  # ~5.98 in (15.2 cm journal/A4 textwidth)


def save_dual(fig, stem: str):
    """Save both vector PDF (for XeLaTeX) and 300-DPI PNG (for Word DOCX)."""
    fig.savefig(FIG_DIR / f"{stem}.pdf", bbox_inches="tight", pad_inches=0.06)
    fig.savefig(FIG_DIR / f"{stem}.png", dpi=300, bbox_inches="tight", pad_inches=0.06)
    plt.close(fig)


def draw_box(ax, x, y, w, h, title, sub="", fc=WHITE, ec=INK, lw=0.95,
             title_color=INK, title_size=7.3, sub_size=5.9, bold=True, ls="-"):
    patch = FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.015,rounding_size=0.07",
        facecolor=fc, edgecolor=ec, linewidth=lw, linestyle=ls, zorder=3
    )
    ax.add_patch(patch)
    if sub:
        lines = sub.count("\n") + 1
        ty = y + h * (0.72 if lines >= 2 else 0.66)
        sy = y + h * (0.31 if lines >= 2 else 0.28)
        ax.text(x + w / 2, ty, title, ha="center", va="center",
                fontsize=title_size, fontweight="bold" if bold else "normal", color=title_color, zorder=4)
        ax.text(x + w / 2, sy, sub, ha="center", va="center",
                fontsize=sub_size, color=SLATE, zorder=4, linespacing=1.28)
    else:
        ax.text(x + w / 2, y + h / 2, title, ha="center", va="center",
                fontsize=title_size, fontweight="bold" if bold else "normal", color=title_color, zorder=4)


def draw_arrow(ax, x1, y1, x2, y2, label="", color=SLATE, ls="-", rad=0.0, lx=None, ly=None, label_size=6.0):
    arr = FancyArrowPatch(
        (x1, y1), (x2, y2),
        arrowstyle="-|>,head_length=4.4,head_width=2.5",
        connectionstyle=f"arc3,rad={rad}",
        color=color, linewidth=0.95, linestyle=ls, zorder=5
    )
    ax.add_patch(arr)
    if label:
        tx = (x1 + x2) / 2 if lx is None else lx
        ty = (y1 + y2) / 2 if ly is None else ly
        ax.text(tx, ty, label, ha="center", va="center", fontsize=label_size, color=color, fontweight="medium",
                bbox=dict(boxstyle="square,pad=0.10", facecolor=WHITE, edgecolor="none", alpha=0.96), zorder=6)


def draw_step_badge(ax, x, y, text, color=NAVY):
    circ = Circle((x, y), 0.135, facecolor=color, edgecolor=WHITE, linewidth=0.6, zorder=7)
    ax.add_patch(circ)
    ax.text(x, y, text, ha="center", va="center", fontsize=5.6, fontweight="bold", color=WHITE, zorder=8)


def add_panel_letter(ax, letter, x=-0.12, y=1.04):
    ax.text(x, y, letter, transform=ax.transAxes, fontsize=9.5, fontweight="bold",
            color=INK, ha="left", va="bottom")


# =============================================================================
# FIG 1: Vector Layered Architecture Blueprint (Numbered Signal Flow)
# =============================================================================
def make_fig1_arch():
    fig, ax = plt.subplots(figsize=(W_IN, 3.88))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 6.55)
    ax.axis("off")

    # Trust boundary bands (clean academic dashed rules)
    ax.add_patch(Rectangle((0.15, 5.20), 7.62, 1.18, fc=LIGHT_BG, ec=RULE, lw=0.75, ls="--", zorder=1))
    ax.text(0.30, 6.20, "端侧呈现层（手机 / 平板 / 桌面自适应 PWA，HTTPS 访问）", fontsize=6.6, fontweight="bold", color=SLATE)

    ax.add_patch(Rectangle((0.15, 1.66), 7.62, 3.18, fc=WHITE, ec=RULE, lw=0.75, ls="--", zorder=1))
    ax.text(7.64, 4.67, "服务端业务与异步智能处理域（2 核 4 GB 单机 / 8 GB Lite 可运行）", fontsize=6.5, fontweight="bold", color=SLATE, ha="right")

    ax.add_patch(Rectangle((0.15, 0.14), 7.62, 1.24, fc=LIGHT_BG, ec=RULE, lw=0.75, ls="--", zorder=1))
    ax.text(0.58, 1.21, "持久化与分片索引底座（内网隔离）", fontsize=6.5, fontweight="bold", color=SLATE, ha="left",
            bbox=dict(boxstyle="square,pad=0.05", facecolor=LIGHT_BG, edgecolor="none"), zorder=4)

    # Layer 1: Client
    draw_box(ax, 0.30, 5.34, 2.28, 0.68, "光学首页与移动拍卷", "真实卷帘示范 · EXIF 脱敏提示", fc=WHITE, ec=INK, title_size=7.1, sub_size=5.7)
    draw_box(ax, 2.80, 5.34, 2.34, 0.68, "双栏看片与校对台", "原图/矫正卷帘 · LaTeX 校对", fc=NAVY_SOFT, ec=NAVY, title_color=NAVY, title_size=7.1, sub_size=5.7)
    draw_box(ax, 5.36, 5.34, 2.26, 0.68, "看板 / 星图 / 复习", "FSRS 队列 · PDF / Anki 导出", fc=WHITE, ec=INK, title_size=7.1, sub_size=5.7)

    # Layer 2 & 3: Java + Queue
    draw_box(ax, 0.62, 3.57, 3.30, 0.90, "Java 业务服务（Spring Boot 3.2）",
             "JWT 鉴权 · 16 表 user_id 隔离\n八态任务机 · 19 Controller · 导出",
             fc=WHITE, ec=INK, title_size=7.0, sub_size=5.7)
    draw_box(ax, 4.42, 3.57, 3.20, 0.90, "异步调度层（Redis + Celery）",
             "vision / agent 双队列解耦 · 轮次锁\n超时守护 · 自动重试 · 死信记录",
             fc=WHITE, ec=INK, title_size=7.0, sub_size=5.7)

    # Layer 4: AI Microservice
    draw_box(ax, 0.96, 1.84, 6.66, 1.12, "Python AI 微服务（FastAPI + 视觉 / 检索 / 归因管线）",
             "OpenCV 透视矫正与页眉脱敏 → 双档 OCR（RapidOCR / PP-OCRv5 / 可选 MinerU）\n"
             "BM25 + bge-small-zh（512 维）FAISS 检索 → 引用 ID 闭合与语义支撑下限三层校验",
             fc=NAVY_SOFT, ec=NAVY, lw=1.1, title_color=NAVY, title_size=7.1, sub_size=5.7)

    # Layer 5: Storage
    draw_box(ax, 0.30, 0.28, 2.25, 0.78, "MySQL / MariaDB", "22 张业务表 · 档案/复习", fc=WHITE, ec=INK, title_size=7.0, sub_size=5.7)
    draw_box(ax, 2.80, 0.28, 2.34, 0.78, "34 学科分片知识包", "4,649 考点 · 41,048 卡片", fc=TEAL_SOFT, ec=TEAL, title_color=TEAL, title_size=7.0, sub_size=5.7)
    draw_box(ax, 5.36, 0.28, 2.26, 0.78, "FAISS 索引与文件卷", "LRU ≤3 分片 · 原图/处理图", fc=WHITE, ec=INK, title_size=7.0, sub_size=5.7)

    # External VLM / LLM (dashed external boundary)
    draw_box(ax, 8.15, 1.84, 1.70, 2.63, "可配置外部\n视觉 / 语言模型",
             "精档手写复核\n约束归因生成\n三档变式题\n(受三层硬校验)",
             fc=WHITE, ec=RULE, ls="--", title_size=7.1, sub_size=5.8)

    # Clean numbered orthogonal flows
    draw_arrow(ax, 2.28, 5.20, 2.28, 4.47, "HTTPS /api", color=NAVY, lx=1.42, ly=4.98)
    draw_step_badge(ax, 2.28, 4.98, "1", NAVY)

    draw_arrow(ax, 3.92, 4.02, 4.42, 4.02, "", color=INK)
    draw_step_badge(ax, 4.17, 4.24, "2", INK)

    draw_arrow(ax, 6.02, 3.57, 6.02, 2.96, "队列消费", color=INK, lx=6.62, ly=3.26)
    draw_step_badge(ax, 5.75, 3.26, "3", INK)

    draw_arrow(ax, 2.55, 2.96, 2.55, 3.57, "HMAC-SHA256 回调", color=TEAL, lx=3.65, ly=3.26)
    draw_step_badge(ax, 2.26, 3.26, "4", TEAL)

    # Java -> MySQL channel on far left (never crosses AI box)
    ax.plot([0.62, 0.42, 0.42], [3.96, 3.96, 1.12], color=SLATE, lw=0.95, zorder=5)
    draw_arrow(ax, 0.42, 1.26, 0.42, 1.06, "", color=SLATE)
    ax.text(0.47, 2.48, "事务\n读写", fontsize=5.6, color=SLATE, ha="left", va="center",
            bbox=dict(boxstyle="square,pad=0.06", facecolor=WHITE, edgecolor="none"))

    draw_arrow(ax, 3.97, 1.84, 3.97, 1.06, "分片加载", color=TEAL, lx=3.36, ly=1.51)
    draw_arrow(ax, 6.49, 1.84, 6.49, 1.06, "向量检索", color=SLATE, lx=7.10, ly=1.51)
    draw_arrow(ax, 7.62, 2.50, 8.15, 2.50, "", color=MUTED, ls="--")
    draw_arrow(ax, 8.15, 2.26, 7.62, 2.26, "", color=MUTED, ls="--")

    fig.tight_layout(pad=0.05)
    save_dual(fig, "fig1_arch")


# =============================================================================
# FIG 2: Vector Two-Panel Mechanism Diagram (Nature a / b labels)
# =============================================================================
def make_fig2_pipeline_guard():
    fig, ax = plt.subplots(figsize=(W_IN, 3.45))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 5.75)
    ax.axis("off")

    # Panel a
    ax.text(0.14, 5.42, "a", fontsize=9.8, fontweight="bold", color=INK)
    ax.text(0.42, 5.42, "八态可观测异步任务状态机（执行轮次版本号与行锁防旧回调覆盖）",
            fontsize=7.4, fontweight="bold", color=INK)
    states = [
        ("CREATED", "建单校验", WHITE, INK),
        ("QUEUED", "入队排队", WHITE, INK),
        ("PARSING", "脱敏切题", NAVY_SOFT, NAVY),
        ("RETRIEVING", "双通道召回", NAVY_SOFT, NAVY),
        ("GENERATING", "校验归因", NAVY_SOFT, NAVY),
        ("SUCCEEDED", "归档就绪", TEAL_SOFT, TEAL),
    ]
    xs = [0.16, 1.79, 3.42, 5.05, 6.68, 8.31]
    for i, (code, zh, fc, ec) in enumerate(states):
        draw_box(ax, xs[i], 4.38, 1.44, 0.74, code, zh, fc=fc, ec=ec, title_color=ec, title_size=6.7, sub_size=5.9)
        if i < len(states) - 1:
            draw_arrow(ax, xs[i] + 1.44, 4.75, xs[i + 1], 4.75, "", color=SLATE)

    draw_box(ax, 3.20, 3.32, 1.90, 0.60, "FAILED（失败 / 死信）", "保留失败原因与堆栈可重试", fc=CRIMSON_SOFT, ec=CRIMSON, title_color=CRIMSON, title_size=6.4, sub_size=5.7)
    draw_box(ax, 6.48, 3.32, 2.04, 0.60, "PARTIAL（部分完成）", "免重识续跑归因阶段", fc=LIGHT_BG, ec=SLATE, title_color=INK, title_size=6.4, sub_size=5.7)
    draw_arrow(ax, 4.14, 4.38, 4.14, 3.92, "", color=CRIMSON, ls="--")
    draw_arrow(ax, 7.40, 4.38, 7.40, 3.92, "", color=SLATE, ls="--")
    draw_arrow(ax, 3.20, 3.62, 2.51, 4.38, "人工重试", color=SLATE, ls=":", rad=-0.20, lx=2.36, ly=3.74, label_size=5.9)

    ax.plot([0.14, 9.84], [3.04, 3.04], color=GRID, lw=0.9, ls="-")

    # Panel b
    ax.text(0.14, 2.74, "b", fontsize=9.8, fontweight="bold", color=INK)
    ax.text(0.42, 2.74, "三层防幻觉引用双校验与人工校对回写闭环",
            fontsize=7.4, fontweight="bold", color=INK)
    draw_box(ax, 0.14, 1.50, 2.06, 0.94, "1. 检索相关性门控", "BM25 + 512 维向量融合\n弱命中直接阻断硬答", fc=WHITE, ec=INK, title_size=6.8, sub_size=5.8)
    draw_box(ax, 2.48, 1.50, 2.04, 0.94, "2. 引用 ID 闭合校验", "结论角标 100% 属于本次\n学科候选知识卡片集", fc=NAVY_SOFT, ec=NAVY, title_color=NAVY, title_size=6.8, sub_size=5.8)
    draw_box(ax, 4.80, 1.50, 2.16, 0.94, "3. 语义支撑下限检查", r"$\cos(\phi(q),\phi(c)) \geq \tau$" + "\n不达标触发重试或拒答", fc=NAVY_SOFT, ec=NAVY, title_color=NAVY, title_size=6.8, sub_size=5.8)
    draw_box(ax, 7.56, 1.50, 2.28, 0.94, "可溯源诊断与人工校对", "原卷坐标 + 卡片原文\n双候选 LaTeX 修正回写", fc=TEAL_SOFT, ec=TEAL, title_color=TEAL, title_size=6.8, sub_size=5.8)

    draw_arrow(ax, 2.20, 1.97, 2.48, 1.97, "", color=INK)
    draw_arrow(ax, 4.52, 1.97, 4.80, 1.97, "", color=INK)
    draw_arrow(ax, 6.96, 1.97, 7.56, 1.97, "通过", color=TEAL, lx=7.26, ly=2.20, label_size=6.0)

    draw_box(ax, 3.10, 0.22, 3.45, 0.72, "受控重试（≤1 次）→ 仍不足则显式拒答", "标记低置信转人工核对，仅保留有据结论", fc=CRIMSON_SOFT, ec=CRIMSON, title_color=CRIMSON, title_size=6.6, sub_size=5.8)
    draw_arrow(ax, 5.88, 1.50, 5.26, 0.94, "未通过", color=CRIMSON, lx=5.96, ly=1.22, label_size=5.9)
    draw_arrow(ax, 6.55, 0.58, 8.70, 1.50, "转人工校对", color=SLATE, ls="--", rad=0.18, lx=8.42, ly=0.64, label_size=5.9)

    fig.tight_layout(pad=0.05)
    save_dual(fig, "fig2_pipeline_guard")


# =============================================================================
# FIG 3: Math-Modeling / Nature 3-Panel Quantitative Analytical Composite
#   a: Stratified Vision & Retrieval Benchmarks (left hero panel)
#   b: 7 Self-Authored University Shards: Cards vs Retrieval P50 Latency (top right)
#   c: 3-Layer Citation Guard Ablation with B&W-safe hatch + delta callout (bottom right)
# =============================================================================
def make_fig3_benchmark():
    fig = plt.figure(figsize=(W_IN, 4.05))
    # Explicit print-margin gridspec honoring matplotlib margin-overflow rule
    gs = fig.add_gridspec(
        2, 2,
        width_ratios=[1.22, 1.0],
        height_ratios=[1.05, 1.0],
        left=0.22, right=0.97, top=0.92, bottom=0.11,
        wspace=0.38, hspace=0.52,
    )

    # --- Panel a (Hero Left, spans both rows) ---
    ax_a = fig.add_subplot(gs[:, 0])
    labels = [
        "单双栏版面判定\n(n=12 页)",
        "快档题号切分 F1\n(10 页 44 题)",
        "题干字符召回\n(快档合成卷)",
        "知识点 Top-3\n(n=44 文本)",
        "精档手写作答\n(历史标注)",
        "9 科同义改写\nRecall@5 (n=90)",
    ]
    vals = [100.0, 100.0, 99.19, 97.73, 84.35, 78.89]
    y = np.arange(len(labels))

    # Solid navy for >=90% achieved, hatched steel-slate for active optimization frontier (B&W print readable!)
    for idx, v in enumerate(vals):
        is_high = v >= 90.0
        bar = ax_a.barh(
            idx, v, height=0.54,
            color=NAVY if is_high else "#CBD5E1",
            edgecolor=NAVY if is_high else SLATE,
            linewidth=0.8,
            hatch="" if is_high else "///",
            zorder=3,
        )
        ax_a.text(v + 1.8, idx, f"{v:.1f}%", va="center", ha="left",
                  fontsize=6.9, fontweight="bold", color=INK)

    ax_a.axvline(90.0, color=CRIMSON, linestyle="--", linewidth=0.95, zorder=2)
    ax_a.text(91.8, 5.42, "90% 门槛", ha="left", va="bottom", fontsize=6.0, fontweight="bold", color=CRIMSON)

    ax_a.set_yticks(y)
    ax_a.set_yticklabels(labels, fontsize=6.7, color=INK)
    ax_a.invert_yaxis()
    ax_a.set_xlim(0, 122)
    ax_a.set_xticks([0, 25, 50, 75, 100])
    ax_a.tick_params(axis="x", labelsize=6.7)
    ax_a.set_xlabel("实测指标比例（%）", fontsize=7.2, color=INK, labelpad=4)
    ax_a.set_title("分层视觉解析与跨科检索基准", fontsize=7.6, fontweight="bold", color=INK, pad=6)
    ax_a.grid(axis="x", linestyle="--", linewidth=0.5, color=GRID, zorder=1)
    add_panel_letter(ax_a, "a", x=-0.38, y=1.03)

    # --- Panel b (Top Right: 11 University Shards Size vs P50 Retrieval Latency) ---
    ax_b = fig.add_subplot(gs[0, 1])
    # Exact verified numbers from Table 5 (data/knowledge/subjects/registry.json)
    # Use data-space xytext to guarantee zero overlap across all 11 university shards
    univ_data = [
        ("数电", 283, 13.59, 62, (105, 18.7), True, "left"),
        ("模电", 289, 15.24, 51, (405, 17.6), True, "left"),
        ("C语言", 230, 13.44, 46, (84, 15.6), True, "left"),
        ("大物", 310, 13.41, 38, (415, 13.5), True, "left"),
        ("数据库", 102, 0.82, 17, (86, 9.2), True, "left"),
        ("软工", 103, 0.84, 17, (86, 5.8), True, "left"),
        ("线代", 157, 1.28, 29, (225, 8.8), True, "left"),
        ("离散", 175, 0.75, 30, (285, 5.8), True, "left"),
        ("高数", 225, 1.36, 36, (382, 9.0), True, "left"),
        ("概率论", 220, 0.76, 39, (382, 2.1), True, "left"),
        ("408", 576, 5.80, 114, (576, 9.5), False, "center"),
    ]
    cards = np.array([d[1] for d in univ_data])
    lat = np.array([d[2] for d in univ_data])
    edges = np.array([d[3] for d in univ_data])

    ax_b.scatter(cards, lat, s=edges * 0.90 + 18, c=TEAL, edgecolors=INK, linewidth=0.75, alpha=0.88, zorder=4)
    for name, c, l, e, (tx, ty), use_line, align in univ_data:
        kw = dict(arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.55, shrinkA=1, shrinkB=4)) if use_line else {}
        ax_b.annotate(
            f"{name} ({l:.1f})",
            xy=(c, l), xytext=(tx, ty), textcoords="data",
            fontsize=5.4, color=INK, ha=align, va="center", zorder=5, **kw,
        )
    ax_b.axhline(20.0, color=SLATE, linestyle=":", linewidth=0.85, zorder=2)
    ax_b.text(632, 20.5, "20 ms 交互上界", ha="right", va="bottom", fontsize=5.6, color=SLATE)
    ax_b.set_xlim(75, 645)
    ax_b.set_ylim(0, 23.2)
    ax_b.tick_params(labelsize=6.5)
    ax_b.set_xlabel("知识卡片数（张，点径=先修边）", fontsize=6.8, color=INK, labelpad=3)
    ax_b.set_ylabel("检索 P50（ms）", fontsize=6.8, color=INK, labelpad=3)
    ax_b.set_title("11 门自建大学分片规模与时延", fontsize=7.5, fontweight="bold", color=INK, pad=6)
    ax_b.grid(True, linestyle="--", linewidth=0.45, color=GRID, zorder=1)
    add_panel_letter(ax_b, "b", x=-0.22, y=1.06)

    # --- Panel c (Bottom Right: 3-Layer Guard Ablation with B&W hatch & delta annotation) ---
    ax_c = fig.add_subplot(gs[1, 1])
    cats = ["关闭校验\n(n=44)", "开启三层校验\n(n=44)"]
    viol = [4.55, 0.00]
    refuse = [0.00, 9.09]
    x = np.arange(len(cats))
    w = 0.34

    b1 = ax_c.bar(x - w / 2, viol, width=w, color=CRIMSON, edgecolor=INK, linewidth=0.7, label="引用违规率", zorder=3)
    b2 = ax_c.bar(x + w / 2, refuse, width=w, color=TEAL_SOFT, edgecolor=TEAL, linewidth=0.9, hatch="///", label="主动拒答率", zorder=3)

    for bar in b1:
        h = bar.get_height()
        ax_c.text(bar.get_x() + bar.get_width() / 2, h + 0.35, f"{h:.2f}%",
                  ha="center", va="bottom", fontsize=6.2, fontweight="bold", color=CRIMSON if h > 0 else INK)
    for bar in b2:
        h = bar.get_height()
        ax_c.text(bar.get_x() + bar.get_width() / 2, h + 0.35, f"{h:.2f}%",
                  ha="center", va="bottom", fontsize=6.2, fontweight="bold", color=TEAL if h > 0 else MUTED)

    # Direct delta drop callout
    ax_c.annotate(
        r"$\Delta = -4.55\,$pp",
        xy=(1 - w / 2, 1.3), xytext=(0.18, 8.2),
        fontsize=6.2, fontweight="bold", color=CRIMSON,
        arrowprops=dict(arrowstyle="->", color=CRIMSON, lw=0.85, connectionstyle="arc3,rad=0.18"),
        zorder=5,
    )

    ax_c.set_xticks(x)
    ax_c.set_xticklabels(cats, fontsize=6.6, color=INK)
    ax_c.set_ylim(0, 12.8)
    ax_c.set_yticks([0, 4, 8, 12])
    ax_c.tick_params(axis="y", labelsize=6.5)
    ax_c.set_ylabel("比例（%）", fontsize=6.8, color=INK, labelpad=3)
    ax_c.set_title("三层引用校验消融对照", fontsize=7.5, fontweight="bold", color=INK, pad=6)
    ax_c.grid(axis="y", linestyle="--", linewidth=0.45, color=GRID, zorder=1)
    ax_c.legend(loc="upper left", fontsize=6.0, ncol=1, handlelength=1.4, borderaxespad=0.2)
    add_panel_letter(ax_c, "c", x=-0.22, y=1.06)

    save_dual(fig, "fig3_benchmark")


# =============================================================================
# FIG 4: High-Res 300-DPI Nature 4-Panel UI Image Plate (a, b, c, d)
#   Uses NEW darkroom homepage + REAL scanned 《高等数学 a-2》 paper in TaskDetailView!
# =============================================================================
def make_fig4_ui_showcase():
    if not SHOT_DIR.exists():
        print(f"Skipping fig4_ui_showcase regeneration (source shots dir absent; keeping committed {FIG_DIR / 'fig4_ui_showcase.png'}).")
        return
    panels = [
        ("a_home.png", "a", "深海蓝灰光学暗室首页与实拍卷交互灯箱（34 科底座）"),
        ("b_task.png", "b", "实拍《高等数学 a-2》归因台：卷帘、公式与引用闭合"),
        ("c_dash.png", "c", "学情诊断看板：综合掌握度、三维星核与先修预警"),
        ("d_sphere.png", "d", "3D 无限球面知识星图与 Obsidian 双链知识库"),
    ]
    W = 1796
    PAD = 24
    GAP = 26
    CAP_H = 44
    CELL_W = (W - 2 * PAD - GAP) // 2
    CELL_H = 520
    H = PAD * 2 + CELL_H * 2 + CAP_H * 2 + GAP

    canvas = Image.new("RGB", (W, H), "#FFFFFF")
    draw = ImageDraw.Draw(canvas)
    try:
        font_cap = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 23)
        font_tag = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 26)
    except Exception:
        font_cap = ImageFont.load_default()
        font_tag = font_cap

    positions = [
        (PAD, PAD),
        (PAD + CELL_W + GAP, PAD),
        (PAD, PAD + CELL_H + CAP_H + GAP),
        (PAD + CELL_W + GAP, PAD + CELL_H + CAP_H + GAP),
    ]

    for (fname, letter, label), (x0, y0) in zip(panels, positions):
        p = SHOT_DIR / fname
        im = Image.open(p).convert("RGB")
        # Anonymize bottom-left account badge & top-right login toast on logged-in workspace shots
        if fname != "a_home.png":
            d_im = ImageDraw.Draw(im)
            sx = int(im.width * 0.125)
            sy0 = int(im.height * 0.935)
            d_im.rectangle((0, sy0, sx, im.height), fill="#0D1626")
        if fname == "c_dash.png":
            d_im = ImageDraw.Draw(im)
            d_im.rectangle((int(im.width * 0.72), int(im.height * 0.042), int(im.width * 0.985), int(im.height * 0.095)), fill="#0F172A")
        scale = min(CELL_W / im.width, CELL_H / im.height)
        nw, nh = int(im.width * scale), int(im.height * scale)
        resized = im.resize((nw, nh), Image.Resampling.LANCZOS)
        bg = Image.new("RGB", (CELL_W, CELL_H), "#101925")
        bg.paste(resized, ((CELL_W - nw) // 2, (CELL_H - nh) // 2))
        canvas.paste(bg, (x0, y0))

        # Crisp hairline academic frame + Nature lowercase letter cleanly in caption strip (zero overlap on UI!)
        draw.rectangle((x0, y0, x0 + CELL_W - 1, y0 + CELL_H - 1), outline="#9AA4B2", width=2)
        draw.text((x0 + 6, y0 + CELL_H + CAP_H // 2), letter, fill=NAVY, font=font_tag, anchor="lm")
        draw.text((x0 + 34, y0 + CELL_H + CAP_H // 2), label, fill=INK, font=font_cap, anchor="lm")

    canvas.save(FIG_DIR / "fig4_ui_showcase.png", dpi=(300, 300))


# =============================================================================
# FIG 5: Vector Math-Modeling Milestone Gantt (B&W Hatch Safe + Diamond Markers)
# =============================================================================
def make_fig5_roadmap():
    fig, ax = plt.subplots(figsize=(W_IN, 2.95))
    tasks = [
        ("M1 需求架构与 34 学科知识底座", 0.0, 1.6, TEAL, TEAL, "", WHITE, "已完成"),
        ("M2 核心闭环开发、全栈回归与公网部署", 1.2, 1.55, TEAL, TEAL, "", WHITE, "已完成"),
        ("M3 区域初赛计划书定稿与官网提交", 2.4, 1.1, NAVY, NAVY, "", WHITE, "当前阶段"),
        ("M4 复杂手写补测、Android 真机与开放能力", 3.5, 1.4, "#E2E8F0", SLATE, "///", INK, "拟执行"),
        ("M5 小范围独立用户对照试用与指标核验", 4.5, 1.5, "#E2E8F0", SLATE, "///", INK, "拟执行"),
        ("M6 区域复赛 / 全国赛文档、源码与答辩冲刺", 5.8, 1.8, "#F1F5F9", MUTED, "...", INK, "拟执行"),
    ]
    y = np.arange(len(tasks))
    for i, (name, start, dur, fc, ec, hatch, tcol, tag) in enumerate(tasks):
        ax.barh(i, dur, left=start, height=0.54, facecolor=fc, edgecolor=ec,
                linewidth=0.9, hatch=hatch, zorder=3)
        # Milestone completion diamond at bar end
        ax.scatter([start + dur], [i], marker="D", s=22, color=ec, edgecolor=WHITE, linewidth=0.5, zorder=5)
        ax.text(start + dur / 2, i, tag, va="center", ha="center",
                fontsize=6.4, fontweight="bold", color=tcol,
                bbox=dict(boxstyle="square,pad=0.10", facecolor=WHITE, edgecolor="none", alpha=0.96) if hatch else None,
                zorder=4)

    ax.axvline(3.06, color=NAVY, linestyle="--", linewidth=1.0, zorder=2)
    ax.text(2.96, -0.68, "2027.01.02 当前节点", ha="right", va="bottom", fontsize=6.7, color=NAVY, fontweight="bold")
    ax.axvline(3.50, color=CRIMSON, linestyle=":", linewidth=1.15, zorder=2)
    ax.text(3.60, -0.68, "2027.01.15 初赛截止", ha="left", va="bottom", fontsize=6.7, color=CRIMSON, fontweight="bold")

    ax.set_yticks(y)
    ax.set_yticklabels([t[0] for t in tasks], fontsize=6.9, color=INK)
    ax.invert_yaxis()
    ax.set_ylim(5.6, -1.08)
    ax.set_xlim(0, 8.2)
    ax.set_xticks([0, 1, 2, 3, 4, 5, 6, 7])
    ax.set_xticklabels(["2026.10", "2026.11", "2026.12", "2027.01", "2027.02", "2027.03", "2027.04", "2027.05"],
                       fontsize=6.7, color=SLATE)
    ax.set_xlabel("赛程时间轴（年.月，实心=已达成/进行中，斜纹/点纹=拟执行）", fontsize=6.9, color=INK, labelpad=4)
    ax.grid(axis="x", linestyle="--", linewidth=0.5, color=GRID, zorder=1)

    fig.tight_layout(pad=0.18)
    save_dual(fig, "fig5_roadmap")


if __name__ == "__main__":
    make_fig1_arch()
    make_fig2_pipeline_guard()
    make_fig3_benchmark()
    make_fig4_ui_showcase()
    make_fig5_roadmap()
    print("Base 5 figures done.")


# =============================================================================
# NEW FIG C1: Traditional Fragmented Workflow vs Zhiyue Continuous Loop
# =============================================================================
def make_fig_c1_workflow():
    fig, ax = plt.subplots(figsize=(W_IN, 3.25))
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 5.5)
    ax.axis("off")

    # Top track: Traditional tools 4 breakpoints
    ax.add_patch(Rectangle((0.12, 3.30), 9.76, 1.98, fc=CRIMSON_SOFT, ec=CRIMSON, lw=0.8, ls="--", zorder=1))
    ax.text(0.28, 5.02, "传统零散学习路径：资料割裂与四重断层", fontsize=7.0, fontweight="bold", color=CRIMSON)

    old_nodes = [
        (0.28, 3.55, 2.08, 1.15, "① 手机相册 / 普通扫描", "双栏公式揉成纯文本\n回查原卷需手动翻找"),
        (2.74, 3.55, 2.12, 1.15, "② 通用对话大模型", "单次孤立对话无档案\n糊图易误推或编造定理"),
        (5.24, 3.55, 2.08, 1.15, "③ 静态错题本 / Anki", "人工手填考点标签\n缺少上游先修溯源"),
        (7.68, 3.55, 2.04, 1.15, "④ 考前多端切换盲翻", "原卷/笔记/卡片分散\n时间耗在已掌握内容"),
    ]
    for x, y, w, h, t, s in old_nodes:
        draw_box(ax, x, y, w, h, t, s, fc=WHITE, ec=CRIMSON, lw=0.85, title_color=CRIMSON, title_size=6.8, sub_size=5.55)

    for bx in (2.55, 5.05, 7.50):
        ax.text(bx, 4.12, "×", ha="center", va="center", fontsize=12.5, fontweight="bold", color=CRIMSON, zorder=6)

    # Bottom track: Zhiyue continuous loop
    ax.add_patch(Rectangle((0.12, 0.16), 9.76, 2.86, fc=NAVY_SOFT, ec=NAVY, lw=0.9, ls="-", zorder=1))
    ax.text(0.28, 2.76, "知阅启思连续研学闭环：可核对档案为主轴，人始终保有最终控制权", fontsize=7.0, fontweight="bold", color=NAVY)

    new_nodes = [
        (0.28, 1.16, 1.72, 1.24, "1. 拍卷预处理", "EXIF 剥离 + 透视\n页眉隐私脱敏遮蔽"),
        (2.22, 1.16, 1.72, 1.24, "2. 双档切题锚定", "快/精双档同契约\n题框 bbox 原卷定位"),
        (4.16, 1.16, 1.76, 1.24, "3. 三层校验归因", "34 学科约束召回\nID 闭合 + 语义下限"),
        (6.14, 1.16, 1.72, 1.24, "4. 先修反事实沙盘", "贝叶斯掌握度平滑\n3 层上游薄弱回溯"),
        (8.08, 1.16, 1.64, 1.24, "5. 复习与导出", "FSRS 间隔排程\nPDF/Obsidian/Anki"),
    ]
    for idx, (x, y, w, h, t, s) in enumerate(new_nodes):
        fc = TEAL_SOFT if idx in (2, 4) else WHITE
        ec = TEAL if idx in (2, 4) else NAVY
        tc = TEAL if idx in (2, 4) else NAVY
        draw_box(ax, x, y, w, h, t, s, fc=fc, ec=ec, lw=0.95, title_color=tc, title_size=6.7, sub_size=5.5)

    for ax1, ax2 in [(2.00, 2.22), (3.94, 4.16), (5.92, 6.14), (7.86, 8.08)]:
        draw_arrow(ax, ax1, 1.78, ax2, 1.78, "", color=NAVY)

    # Human control anchors strip (4 evenly spaced boxes, symmetrical arrows for box 4)
    anchors = [
        (1.14, "控制①：卷帘复核遮蔽"),
        (3.48, "控制②：双候选 LaTeX"),
        (5.82, "控制③：卡片原文核验"),
        (8.16, "控制④：自评调参写回"),
    ]
    for cx, txt in anchors:
        draw_box(ax, cx - 0.96, 0.34, 1.92, 0.48, txt, "", fc=WHITE, ec=TEAL, lw=0.75, title_color=INK, title_size=5.35, bold=False)
    draw_arrow(ax, 1.14, 0.82, 1.14, 1.15, "", color=TEAL, ls=":")
    draw_arrow(ax, 3.48, 0.82, 3.08, 1.15, "", color=TEAL, ls=":")
    draw_arrow(ax, 5.82, 0.82, 5.04, 1.15, "", color=TEAL, ls=":")
    draw_arrow(ax, 7.60, 0.82, 7.00, 1.15, "", color=TEAL, ls=":")
    draw_arrow(ax, 8.72, 0.82, 8.90, 1.15, "", color=TEAL, ls=":")

    fig.tight_layout(pad=0.12)
    save_dual(fig, "fig_c1_workflow")


# =============================================================================
# NEW FIG C2a: Real Exam Vision Preprocessing, Masking, HSV Separation & BBox
# =============================================================================
def make_fig_c2_vision_pipeline():
    import cv2

    sample_path = ROOT / "data" / "samples" / "papers" / "real_exams" / "R03_univ_gaoshu.png"
    img_bgr = cv2.imdecode(np.fromfile(str(sample_path), dtype=np.uint8), cv2.IMREAD_COLOR)
    if img_bgr is None:
        raise FileNotFoundError(f"Missing sample paper: {sample_path}")

    H, W = img_bgr.shape[:2]
    # Strict anonymization WITHOUT cutting 《高等数学 a-2》 title:
    paper_sample = img_bgr[int(H * 0.040):int(H * 0.045), int(W * 0.05):int(W * 0.15)]
    paper_bg = np.median(paper_sample.reshape(-1, 3), axis=0).astype(np.uint8)
    img_bgr = img_bgr.copy()
    img_bgr[0:int(H * 0.039), :] = paper_bg
    img_rgb = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB)

    # Panel b base: Adaptive illumination normalization (masking drawn as crisp vector patches below)
    gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
    bg = cv2.medianBlur(gray, 35)
    norm = np.clip((gray.astype(np.float32) / (bg.astype(np.float32) + 1e-3)) * 246.0, 0, 255).astype(np.uint8)
    norm_rgb = cv2.cvtColor(norm, cv2.COLOR_GRAY2RGB)

    # Panel c: Anti-aliased continuous-redness extraction + connected-component despeckle on 14% ghost paper
    b_ch, g_ch, r_ch = cv2.split(img_bgr.astype(np.float32))
    redness = r_ch - np.maximum(g_ch, b_ch)
    hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
    # Require strong saturation (>=78) & ink darkness (norm<215) so warm paper shadows at bottom edge never leak
    hue_ok = ((hsv[:, :, 0] <= 12) | (hsv[:, :, 0] >= 162)) & (hsv[:, :, 1] >= 78) & (norm < 215)
    bin_mask = ((redness >= 24.0) & hue_ok).astype(np.uint8)
    # Remove tiny isolated paper speckles (< 10 px), keep genuine thin strokes intact
    num_lbl, labels, stats, _ = cv2.connectedComponentsWithStats(bin_mask, connectivity=8)
    clean_mask = np.zeros_like(bin_mask)
    for k in range(1, num_lbl):
        if stats[k, cv2.CC_STAT_AREA] >= 10:
            clean_mask[labels == k] = 1
    # Smooth alpha mask (anti-aliased, zero blocky dilation)
    alpha = np.clip((redness - 18.0) / 42.0, 0.0, 1.0) * cv2.GaussianBlur(clean_mask.astype(np.float32), (3, 3), 0.55)
    alpha = np.clip(alpha * 1.35, 0.0, 1.0)[..., None]
    # 14% faded cool-gray paper context so every red stroke visually anchors to its question
    ghost_bg = (255.0 - (255.0 - norm_rgb.astype(np.float32)) * 0.14)
    crimson_ink = np.array([186.0, 38.0, 44.0], dtype=np.float32)
    ink_rgb = np.clip(ghost_bg * (1.0 - alpha) + crimson_ink * alpha, 0, 255).astype(np.uint8)

    fig, axes = plt.subplots(1, 4, figsize=(W_IN, 2.75))
    panels = [
        (img_rgb, "a", "手机实拍原图", "光照不均 + 敏感页眉区"),
        (norm_rgb, "b", "光照矫正与脱敏", "均值 195.33 ms/页\n遮蔽考号/密封线"),
        (ink_rgb, "c", "HSV 红笔作答分离", "淡化印刷底稿\n无噪点提取手写轨迹"),
        (norm_rgb, "d", "题框锚定与待校对", "Q1-Q7 矢量定位\n橙框=低置信标黄"),
    ]
    for idx, (ax, (im_arr, letter, title, sub)) in enumerate(zip(axes, panels)):
        ax.imshow(im_arr, interpolation="lanczos")
        ax.set_xticks([])
        ax.set_yticks([])
        for sp in ("top", "right", "bottom", "left"):
            ax.spines[sp].set_visible(True)
            ax.spines[sp].set_color(RULE)
            ax.spines[sp].set_linewidth(0.8)
        ax.set_title(f"{letter}  {title}", fontsize=7.0, fontweight="bold", color=INK, pad=4)
        ax.set_xlabel(sub, fontsize=5.8, color=SLATE, labelpad=3)

        # Crisp vector overlays for Panel b (privacy mask) and Panel d (Q1-Q7 boxes)
        if idx == 1:
            ax.add_patch(Rectangle((W * 0.04, H * 0.095), W * 0.915, H * 0.10,
                                   fc="#121926", ec="none", zorder=4))
            ax.text(W * 0.498, H * 0.145, "页眉隐私脱敏区", ha="center", va="center",
                    fontsize=4.8, fontweight="bold", color="#E2E8F0", zorder=5)
            ax.add_patch(Rectangle((W * 0.008, H * 0.21), W * 0.024, H * 0.76,
                                   fc="#121926", ec="none", zorder=4))
        elif idx == 3:
            boxes = [
                ("Q1", 0.042, 0.238, 0.89, 0.312, NAVY),
                ("Q2", 0.042, 0.320, 0.89, 0.364, NAVY),
                ("Q3", 0.042, 0.368, 0.62, 0.416, "#D97706"),
                ("Q4", 0.042, 0.422, 0.89, 0.468, NAVY),
                ("Q5", 0.042, 0.472, 0.87, 0.520, NAVY),
                ("Q6", 0.042, 0.524, 0.94, 0.605, NAVY),
                ("Q7", 0.042, 0.698, 0.93, 0.955, TEAL),
            ]
            for qid, x0f, y0f, x1f, y1f, col in boxes:
                x0, y0, bw, bh = W * x0f, H * y0f, W * (x1f - x0f), H * (y1f - y0f)
                ax.add_patch(Rectangle((x0, y0), bw, bh, fc="none", ec=col, lw=0.75, zorder=4))
                ax.text(x0 + 2, y0 - 1, qid, ha="left", va="bottom", fontsize=4.1, fontweight="bold", color=WHITE,
                        bbox=dict(boxstyle="square,pad=0.14", fc=col, ec="none"), zorder=5)

    fig.tight_layout(pad=0.35, w_pad=0.6)
    save_dual(fig, "fig_c2_vision_pipeline")


# =============================================================================
# NEW FIG C2b: 3-Layer Prereq Counterfactual + Cold-Start Bayesian + FSRS
# =============================================================================
def make_fig_c2_prereq_fsrs():
    fig = plt.figure(figsize=(W_IN, 2.52))
    gs = fig.add_gridspec(1, 3, width_ratios=[1.22, 1.0, 1.0], wspace=0.38)

    # Panel a: 3-Layer Prereq Graph & Counterfactual Uplift
    ax1 = fig.add_subplot(gs[0, 0])
    ax1.set_xlim(0, 10)
    ax1.set_ylim(0, 8)
    ax1.axis("off")
    add_panel_letter(ax1, "a", x=-0.04, y=1.02)
    ax1.text(0.8, 7.8, "3 层先修图与反事实推演", fontsize=6.9, fontweight="bold", color=INK)

    draw_box(ax1, 0.2, 5.4, 4.3, 1.5, "极限与连续", "掌握 82%（稳定）", fc=LIGHT_BG, ec=STEEL, title_size=6.0, sub_size=4.95)
    draw_box(ax1, 5.1, 5.4, 4.7, 1.5, "导数与微分", "根因：45% → 85%", fc=CRIMSON_SOFT, ec=CRIMSON, title_color=CRIMSON, title_size=6.0, sub_size=4.95)
    draw_box(ax1, 2.3, 2.8, 5.4, 1.5, "偏导数与全微分", "预期增益 +18.4 pp", fc=NAVY_SOFT, ec=NAVY, title_color=NAVY, title_size=6.1, sub_size=5.0)
    draw_box(ax1, 0.2, 0.3, 4.4, 1.45, "多元函数极值", "增益 +12.1 pp", fc=TEAL_SOFT, ec=TEAL, title_color=TEAL, title_size=6.0, sub_size=5.0)
    draw_box(ax1, 5.2, 0.3, 4.6, 1.45, "二重积分计算", "增益 +9.6 pp", fc=TEAL_SOFT, ec=TEAL, title_color=TEAL, title_size=6.0, sub_size=5.0)

    draw_arrow(ax1, 2.35, 5.4, 4.1, 4.3, "", color=STEEL)
    draw_arrow(ax1, 7.45, 5.4, 5.9, 4.3, "+40% 拖动", color=CRIMSON, lx=7.65, ly=4.85, label_size=5.1)
    draw_arrow(ax1, 4.2, 2.8, 2.4, 1.75, "", color=NAVY)
    draw_arrow(ax1, 5.8, 2.8, 7.5, 1.75, "", color=NAVY)

    # Panel b: Cold-Start Bayesian Prior Smoothing vs Raw Accuracy
    ax2 = fig.add_subplot(gs[0, 1])
    add_panel_letter(ax2, "b", x=-0.16, y=1.02)
    n_obs = np.arange(1, 9)
    outcomes = np.array([0, 1, 1, 0, 1, 1, 1, 1], dtype=float)
    raw_acc = np.cumsum(outcomes) / n_obs * 100
    # Beta(2, 2) prior smoothing + EMA trend
    bayes_mean = (2.0 + np.cumsum(outcomes)) / (4.0 + n_obs) * 100
    ci_half = 1.645 * np.sqrt((bayes_mean / 100) * (1 - bayes_mean / 100) / (4.0 + n_obs)) * 100

    ax2.plot(n_obs, raw_acc, color=CRIMSON, ls="--", marker="o", ms=3.5, lw=1.05, label="原始正确率")
    ax2.plot(n_obs, bayes_mean, color=NAVY, ls="-", marker="s", ms=3.5, lw=1.35, label="贝叶斯平滑")
    ax2.fill_between(n_obs, np.clip(bayes_mean - ci_half, 0, 100), np.clip(bayes_mean + ci_half, 0, 100),
                     color=NAVY, alpha=0.14, label="90% 置信带")
    ax2.set_title("冷启动掌握度平滑收敛", fontsize=7.0, fontweight="bold", color=INK, pad=6)
    ax2.set_xlabel("累计作答次数 n（次）", fontsize=6.2, color=INK)
    ax2.set_ylabel("掌握度估计（%）", fontsize=6.2, color=INK)
    ax2.set_xlim(0.7, 8.3)
    ax2.set_ylim(-5, 105)
    ax2.set_xticks([1, 2, 4, 6, 8])
    ax2.tick_params(labelsize=6.0)
    ax2.grid(axis="y", ls="--", lw=0.5, color=GRID)
    ax2.legend(fontsize=5.5, loc="lower right")

    # Panel c: FSRS Power-Law Memory Retention Curve R(t) = (1 + t/(9S))^-1
    ax3 = fig.add_subplot(gs[0, 2])
    add_panel_letter(ax3, "c", x=-0.16, y=1.02)
    t_days = np.linspace(0, 30, 150)
    for S_val, col, ls in [(2, CRIMSON, ":"), (5, STEEL, "--"), (14, NAVY, "-."), (35, TEAL, "-")]:
        R = 100.0 / (1.0 + t_days / (9.0 * S_val))
        ax3.plot(t_days, R, color=col, ls=ls, lw=1.3, label=f"S={S_val} d")
    ax3.axhline(90.0, color=MUTED, ls="--", lw=0.8)
    ax3.text(16.2, 91.6, "90% 复习触发线", ha="center", va="bottom", fontsize=5.2, color=MUTED,
             bbox=dict(boxstyle="square,pad=0.12", facecolor=WHITE, edgecolor="none", alpha=0.92), zorder=5)
    ax3.set_title("FSRS 幂律记忆保留曲线", fontsize=7.0, fontweight="bold", color=INK, pad=6)
    ax3.set_xlabel("距上次复习天数 t（天）", fontsize=6.2, color=INK)
    ax3.set_ylabel("回忆保留率 R(t)（%）", fontsize=6.2, color=INK)
    ax3.set_xlim(0, 30)
    ax3.set_ylim(35, 103)
    ax3.tick_params(labelsize=6.0)
    ax3.grid(axis="y", ls="--", lw=0.5, color=GRID)
    ax3.legend(fontsize=5.4, loc="lower left")

    save_dual(fig, "fig_c2_prereq_fsrs")


# =============================================================================
# NEW FIG C2c: Full-Stack Engineering Scale & Verified E2E/Concurrency Latencies
# =============================================================================
def make_fig_c2_eng_perf():
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(W_IN, 2.55), gridspec_kw={"width_ratios": [1.0, 1.15], "wspace": 0.72})

    # Panel a: Code lines (kLOC) & Automated Tests
    add_panel_letter(ax1, "a", x=-0.16, y=1.03)
    subsystems = ["前端 PWA\n(Vue 3)", "业务后端\n(Java 17)", "AI 微服务\n(Python)"]
    kloc = [61.045, 12.985, 8.025]
    tests = [71, 174, 281]
    x = np.arange(len(subsystems))
    w = 0.36

    b1 = ax1.bar(x - w / 2, kloc, width=w, color=NAVY, edgecolor=INK, lw=0.6, label="代码规模（千行）", zorder=3)
    ax1_r = ax1.twinx()
    ax1_r.spines["top"].set_visible(False)
    b2 = ax1_r.bar(x + w / 2, tests, width=w, color=TEAL_SOFT, edgecolor=TEAL, lw=0.9, hatch="///", label="测试用例（项）", zorder=3)

    for bar, val in zip(b1, kloc):
        ax1.text(bar.get_x() + bar.get_width() / 2, val + 1.2, f"{val:.1f}k", ha="center", va="bottom", fontsize=5.6, fontweight="bold", color=NAVY)
    for bar, val in zip(b2, tests):
        ax1_r.text(bar.get_x() + bar.get_width() / 2, val + 6, f"{val}", ha="center", va="bottom", fontsize=5.6, fontweight="bold", color=TEAL)

    ax1.set_xticks(x)
    ax1.set_xticklabels(subsystems, fontsize=6.0, color=INK)
    ax1.set_ylabel("代码规模（千行）", fontsize=6.1, color=NAVY)
    ax1_r.set_ylabel("测试用例（项）", fontsize=6.1, color=TEAL)
    ax1.set_ylim(0, 78)
    ax1_r.set_ylim(0, 355)
    ax1.tick_params(labelsize=5.9)
    ax1_r.tick_params(labelsize=5.9)
    ax1.set_title("代码与自动化测试分布（525/526）", fontsize=6.6, fontweight="bold", color=INK, pad=6)
    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax1_r.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, labels1 + labels2, fontsize=5.1, loc="upper center", bbox_to_anchor=(0.48, 0.99))

    # Panel b: Verified Real-World Latency Profile (Zero invented sub-metrics)
    add_panel_letter(ax2, "b", x=-0.26, y=1.03)
    stages = [
        "读接口×20并发",
        "光学预处理均值",
        "快档视觉 P50",
        "快档视觉 P95",
        "精档单页视觉",
        "Worker 自愈恢复",
        "2核4G 公网闭环",
    ]
    vals = [0.041, 0.19533, 3.81, 6.13, 10.5, 42.0, 47.0]
    labels = ["18–41 ms (0失败)", "195.33 ms/页", "3.81 s", "6.13 s (≤10s)", "10–11 s", "42.0 s", "47.0 s (真手写)"]
    cols = [TEAL, TEAL, NAVY, NAVY, STEEL, MUTED, CRIMSON]
    yy = np.arange(len(stages))
    bars = ax2.barh(yy, vals, height=0.56, color=cols, edgecolor=INK, lw=0.55, zorder=3)
    for bar, v, lbl in zip(bars, vals, labels):
        ax2.text(v + 1.0, bar.get_y() + bar.get_height() / 2, lbl, va="center", ha="left", fontsize=5.6, fontweight="bold", color=INK)

    ax2.set_yticks(yy)
    ax2.set_yticklabels(stages, fontsize=5.8, color=INK)
    ax2.invert_yaxis()
    ax2.set_xlim(0, 66)
    ax2.set_xlabel("实测耗时（秒，含毫秒级并发）", fontsize=6.0, color=INK)
    ax2.set_title("全链路分段时延与并发实测", fontsize=6.6, fontweight="bold", color=INK, pad=6)
    ax2.tick_params(labelsize=5.9)
    ax2.grid(axis="x", ls="--", lw=0.5, color=GRID, zorder=1)

    save_dual(fig, "fig_c2_eng_perf")


if __name__ == "__main__":
    make_fig_c1_workflow()
    make_fig_c2_vision_pipeline()
    make_fig_c2_prereq_fsrs()
    make_fig_c2_eng_perf()
    print("All 9 Math-Modeling / Nature-grade figures updated cleanly (vector PDF + 300-DPI PNG).")
