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
SHOT_DIR = Path(r"C:\Users\15722\.gemini\antigravity\brain\28db6c67-5a79-4cad-b2d2-2f77e0e1a373\scratch\audit_shots")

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

    draw_box(ax, 3.10, 0.22, 3.45, 0.72, "受控重试（≤1 次）→ 仍不足则显式拒答", "标记低置信转人工核对，绝不编造无依据结论", fc=CRIMSON_SOFT, ec=CRIMSON, title_color=CRIMSON, title_size=6.6, sub_size=5.8)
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
        ("01_home_1280x800.png", "a", "深海蓝灰光学暗室首页与实拍卷交互灯箱"),
        ("clean_task_detail.png", "b", "实拍《高等数学 a-2》归因台：卷帘、公式与引用闭合"),
        ("clean_dashboard.png", "c", "学情诊断看板：综合掌握度、三维星图与先修预警"),
        ("clean_mobile_dashboard.png", "d", "移动终端 390 px 界面：新版首页与底部五槽导航"),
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
        if "mobile" in fname:
            bg = Image.new("RGB", (CELL_W, CELL_H), "#101925")
            im2_path = SHOT_DIR / "13_mobile_home.png"
            im2 = Image.open(im2_path).convert("RGB") if im2_path.exists() else im
            target_h = CELL_H - 28
            for idx, m_im in enumerate([im2, im]):
                tw = int(m_im.width * target_h / m_im.height)
                resized = m_im.resize((tw, target_h), Image.Resampling.LANCZOS)
                total_w = tw * 2 + 40
                sx = (CELL_W - total_w) // 2 + idx * (tw + 40)
                bg.paste(resized, (sx, 14))
                ImageDraw.Draw(bg).rectangle((sx, 14, sx + tw - 1, 14 + target_h - 1), outline="#395575", width=2)
            canvas.paste(bg, (x0, y0))
        else:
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

    ax.axvline(2.72, color=NAVY, linestyle="--", linewidth=1.0, zorder=2)
    ax.text(2.62, -0.68, "2026.12.23 当前节点", ha="right", va="bottom", fontsize=6.7, color=NAVY, fontweight="bold")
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
    print("All 5 Math-Modeling / Nature-grade figures updated cleanly (vector PDF + 300-DPI PNG).")
