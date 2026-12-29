"""Build the 20-slide Qinglv Gold-Leaf × Interactive Web Components defense PPTX for 知阅启思 (V4.0).

Visual & Structural Design:
- Song-Dynasty-inspired mineral blue-green & matte gold-leaf shan-shui paintings on warm raw xuan paper (#F7F4EC).
- Approved P01 Cover, P02 Split Directory (deep azurite × xuan), 5 unique chapter divider paintings,
  2 subtle xuan content-slide textures, and P20 Closing.
- Native vector web-interactive UI components throughout:
  * Dual-trim top scroll bar + interactive 5-chapter breadcrumb/step bar on every content slide
  * Square-corner numbered badges, micro status chips, deep azurite browser chrome with route bars & tabs
  * Native chevron/arrow process chains, horizontal metric progress bars, subtle translucent xuan cards, and → action cues
- Strict factuality: aligned with origin/main = 2b9ea87 (2026-12-27 verified metrics & objective phrasing).
- Strict anonymity: author="", last_modified_by="", comments="", zero school/name/advisor/domain/pricing.
"""
from __future__ import annotations

from pathlib import Path
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import OxmlElement
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
SHOTS = ROOT / ".cache" / "ppt_assets" / "shots"
FIGS = ROOT / "docs" / "preliminary" / "figures"
SAMPLES = ROOT / "frontend" / "public" / "samples"
OUT_DIR = ROOT / "docs" / "ppt"
OUT_DIR.mkdir(parents=True, exist_ok=True)
ASSETS = OUT_DIR / "assets"
OUT_PPTX = OUT_DIR / "知阅启思-参赛答辩PPT.pptx"

# === Qinglv Mineral Blue-Green & Matte Gold-Leaf Palette ===
PAPER = RGBColor(0xF7, 0xF4, 0xEC)          # Warm raw xuan paper
PAPER_CARD = RGBColor(0xFB, 0xF9, 0xF4)     # Bright soft xuan plaque
PAPER_TINT = RGBColor(0xF1, 0xEC, 0xE1)     # Slightly warmer archival tint
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

AZURITE = RGBColor(0x13, 0x2D, 0x46)        # Deep mineral azurite anchor
AZURITE_MID = RGBColor(0x1E, 0x44, 0x66)    # Mid azurite accent
AZURITE_DARK = RGBColor(0x0E, 0x22, 0x36)   # Sleek phone bezel
AZURITE_WASH = RGBColor(0xEA, 0xF0, 0xF6)   # Soft azurite wash
INK = RGBColor(0x18, 0x20, 0x28)            # Deep Hui-ink primary
BODY_INK = RGBColor(0x3D, 0x44, 0x4E)       # Crisp editorial charcoal
MUTED_INK = RGBColor(0x6D, 0x73, 0x7C)      # Subtle warm gray

MALACHITE = RGBColor(0x1D, 0x6A, 0x62)      # Rich mineral malachite green
TEAL_BRIGHT = RGBColor(0x6E, 0xC6, 0xBA)    # Soft jade highlight on dark
TEAL_WASH = RGBColor(0xE6, 0xF2, 0xEF)      # Soft celadon-malachite tint

GOLD = RGBColor(0xB8, 0x8A, 0x44)           # Matte gold leaf (on light)
GOLD_CHEV = RGBColor(0x94, 0x6A, 0x2C)      # Deep burnished gold (high-contrast chevron fill)
GOLD_BRIGHT = RGBColor(0xDF, 0xC1, 0x8A)    # Luminous soft gold (on dark)
GOLD_WASH = RGBColor(0xF6, 0xEF, 0xE2)      # Soft warm gold wash

CINNABAR = RGBColor(0xB8, 0x3B, 0x2A)       # Cinnabar seal red
CINN_WASH = RGBColor(0xFA, 0xEC, 0xE9)      # Soft cinnabar wash

RULE_INK = RGBColor(0xD5, 0xCC, 0xBD)       # Soft xuan hairline
RULE_SOFT = RGBColor(0xE5, 0xDE, 0xD2)      # Delicate inner hairline
DARK_RULE = RGBColor(0x2B, 0x4A, 0x68)      # Subtle divider on dark azurite
TRACK_LIGHT = RGBColor(0xE3, 0xDD, 0xD1)    # Progress bar empty track
GHOST_GREEN = RGBColor(0xDE, 0xE6, 0xDF)    # Subtle pale mineral watermark

IVORY = RGBColor(0xFB, 0xF7, 0xF0)          # Crisp warm ivory on dark/seal
IVORY_SUB = RGBColor(0xDF, 0xDB, 0xD2)      # Secondary ivory on dark

FONT_CN = "Microsoft YaHei"
FONT_MONO = "Consolas"
FONT_SERIF = "SimSun"

W_IN = 13.333
H_IN = 7.5
TOTAL_SLIDES = 20

CHAPTERS = [
    ("01", "项目背景", "痛点洞察 · 竞品对照 · 场景切入", "03–04", AZURITE),
    ("02", "核心功能", "移动拍卷 · 归因校对 · 复习闭环", "05–09", MALACHITE),
    ("03", "核心创新", "范式体验 · 防幻觉机制 · 轻量架构", "10–12", GOLD),
    ("04", "技术工程", "端云架构 · 性能实测 · 质量合规", "13–16", AZURITE_MID),
    ("05", "应用价值", "商业效益 · 社会价值 · 推广规划", "17–19", CINNABAR),
]


# === Low-level XML & Typography Helpers ===
def set_run_font(run, size_pt: float, color: RGBColor, bold: bool = False,
                 font_name: str = FONT_CN, ea_font: str = FONT_CN,
                 char_spacing: int | None = None):
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.font.bold = bold
    run.font.color.rgb = color
    rPr = run._r.get_or_add_rPr()
    if char_spacing is not None:
        rPr.set("spc", str(char_spacing))
    for tag, face in (("a:ea", ea_font), ("a:cs", font_name)):
        el = rPr.find(qn(tag))
        if el is None:
            el = OxmlElement(tag)
            rPr.append(el)
        el.set("typeface", face)


def enable_cjk_kinsoku(p):
    pPr = p._p.get_or_add_pPr()
    pPr.set("eaLnBrk", "1")
    pPr.set("hangingPunct", "1")


def set_bg(slide, color: RGBColor):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_fullbleed_bg(slide, img_path: Path):
    if img_path.exists():
        slide.shapes.add_picture(str(img_path), Inches(0), Inches(0),
                                 width=Inches(W_IN), height=Inches(H_IN))
    else:
        set_bg(slide, PAPER)


def add_shape(slide, shape_type, x, y, w, h, fill=None, line=None, line_pt=0.75,
              radius=None, alpha_pct: int | None = None):
    sh = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    if radius is not None and len(sh.adjustments) > 0:
        sh.adjustments[0] = radius
    if fill is not None:
        sh.fill.solid()
        sh.fill.fore_color.rgb = fill
        if alpha_pct is not None:
            spPr = sh._element.spPr
            solidFill = spPr.find(qn("a:solidFill"))
            if solidFill is not None:
                srgb = solidFill.find(qn("a:srgbClr"))
                if srgb is not None:
                    alpha = OxmlElement("a:alpha")
                    alpha.set("val", str(int(alpha_pct * 1000)))
                    srgb.append(alpha)
    else:
        sh.fill.background()
    if line is not None:
        sh.line.color.rgb = line
        sh.line.width = Pt(line_pt)
    else:
        sh.line.fill.background()
    sh.shadow.inherit = False
    return sh


def add_rect(slide, x, y, w, h, fill=None, line=None, line_pt=0.75,
             radius=None, alpha_pct: int | None = None):
    st = MSO_SHAPE.ROUNDED_RECTANGLE if radius is not None else MSO_SHAPE.RECTANGLE
    return add_shape(slide, st, x, y, w, h, fill=fill, line=line, line_pt=line_pt,
                     radius=radius, alpha_pct=alpha_pct)


def add_circle(slide, cx, cy, d, fill=None, line=None, line_pt=0.75):
    sh = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(cx - d / 2), Inches(cy - d / 2),
                                Inches(d), Inches(d))
    if fill is not None:
        sh.fill.solid()
        sh.fill.fore_color.rgb = fill
    else:
        sh.fill.background()
    if line is not None:
        sh.line.color.rgb = line
        sh.line.width = Pt(line_pt)
    else:
        sh.line.fill.background()
    sh.shadow.inherit = False
    return sh


def add_rule_h(slide, x, y, w, color: RGBColor, thickness_in=0.011):
    return add_rect(slide, x, y, w, thickness_in, fill=color, line=None)


def add_rule_v(slide, x, y, h, color: RGBColor, thickness_in=0.011):
    return add_rect(slide, x, y, thickness_in, h, fill=color, line=None)


def add_outer_shadow(shape, blur_pt=14, dist_pt=6, alpha_pct=22, angle_deg=90):
    spPr = shape._element.spPr
    for old in spPr.findall(qn("a:effectLst")):
        spPr.remove(old)
    effectLst = OxmlElement("a:effectLst")
    outerShdw = OxmlElement("a:outerShdw")
    outerShdw.set("blurRad", str(int(blur_pt * 12700)))
    outerShdw.set("dist", str(int(dist_pt * 12700)))
    outerShdw.set("dir", str(int(angle_deg * 60000)))
    outerShdw.set("algn", "ctr")
    outerShdw.set("rotWithShape", "0")
    srgb = OxmlElement("a:srgbClr")
    srgb.set("val", "132D46")
    alpha = OxmlElement("a:alpha")
    alpha.set("val", str(int(alpha_pct * 1000)))
    srgb.append(alpha)
    outerShdw.append(srgb)
    effectLst.append(outerShdw)
    spPr.append(effectLst)


def add_textbox(slide, x, y, w, h, text="", size=11, color=BODY_INK, bold=False,
                align=PP_ALIGN.LEFT, font_name=FONT_CN, ea_font=FONT_CN,
                line_spacing=1.28, valign=MSO_ANCHOR.TOP, margin=0.0,
                char_spacing=None, word_wrap=True):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = word_wrap
    tf.vertical_anchor = valign
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Inches(margin)
    if text:
        for idx, line in enumerate(text.split("\n")):
            p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
            p.alignment = align
            p.line_spacing = line_spacing
            enable_cjk_kinsoku(p)
            r = p.add_run()
            r.text = line
            set_run_font(r, size, color, bold, font_name=font_name, ea_font=ea_font,
                         char_spacing=char_spacing)
    return tb


def add_rich_para(slide, x, y, w, h, segments, align=PP_ALIGN.LEFT,
                  valign=MSO_ANCHOR.TOP, line_spacing=1.22, word_wrap=True):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = word_wrap
    tf.vertical_anchor = valign
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Inches(0)
    p = tf.paragraphs[0]
    p.alignment = align
    p.line_spacing = line_spacing
    enable_cjk_kinsoku(p)
    for txt, sz, col, bld, fn in segments:
        r = p.add_run()
        r.text = txt
        set_run_font(r, sz, col, bld, font_name=fn, ea_font=FONT_CN)
    return tb


def add_multi_paras(slide, x, y, w, h, paras: list[tuple[str, str]],
                    size=9.5, color=BODY_INK, lead_color=INK, line_spacing=1.34,
                    space_after=5, valign=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = valign
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = Inches(0)
    for idx, (lead, body) in enumerate(paras):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.line_spacing = line_spacing
        p.space_after = Pt(space_after)
        enable_cjk_kinsoku(p)
        if lead:
            r1 = p.add_run()
            r1.text = lead
            set_run_font(r1, size, lead_color, bold=True)
        if body:
            r2 = p.add_run()
            r2.text = body
            set_run_font(r2, size, color, bold=False)
    return tb


# === Neo-Chinese & Web-Interactive Reusable UI Components ===
def add_cinnabar_seal(slide, x: float, y: float, size: float = 0.36, char: str = "研"):
    sh = add_rect(slide, x, y, size, size, fill=CINNABAR, line=None, radius=0.14)
    inset = 0.036
    add_rect(slide, x + inset, y + inset, size - 2 * inset, size - 2 * inset,
             fill=None, line=IVORY, line_pt=0.65, radius=0.10)
    add_textbox(slide, x, y, size, size, text=char, size=size * 38, color=IVORY,
                bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
                font_name=FONT_SERIF, ea_font=FONT_SERIF, line_spacing=1.0)
    return sh


def add_oriental_corners(slide, margin_x=0.38, margin_y=0.34, length=0.30,
                         col_tl=GOLD, col_br=AZURITE):
    add_rule_h(slide, margin_x, margin_y, length, col_tl, thickness_in=0.022)
    add_rule_v(slide, margin_x, margin_y, length, col_tl, thickness_in=0.022)
    add_rule_h(slide, W_IN - margin_x - length, margin_y, length, col_br, thickness_in=0.022)
    add_rule_v(slide, W_IN - margin_x - 0.022, margin_y, length, col_br, thickness_in=0.022)


def add_num_badge(slide, x, y, num_str: str, size=0.28, fill=AZURITE, text_color=IVORY,
                  font_size=9.5, radius=0.16):
    add_rect(slide, x, y, size, size, fill=fill, line=None, radius=radius)
    add_textbox(slide, x, y, size, size, text=num_str, size=font_size, color=text_color,
                bold=True, font_name=FONT_MONO, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE,
                line_spacing=1.0, word_wrap=False)


def add_chip(slide, x, y, w, h, text: str, fill=TEAL_WASH, line=MALACHITE,
             text_color=MALACHITE, size=7.6, bold=True, line_pt=0.55,
             font_name=FONT_CN, radius=0.18, alpha_pct=None):
    add_rect(slide, x, y, w, h, fill=fill, line=line, line_pt=line_pt,
             radius=radius, alpha_pct=alpha_pct)
    add_textbox(slide, x, y, w, h, text=text, size=size, color=text_color,
                bold=bold, font_name=font_name, align=PP_ALIGN.CENTER,
                valign=MSO_ANCHOR.MIDDLE, line_spacing=1.0, word_wrap=False)


def add_card(slide, x, y, w, h, fill=PAPER_CARD, line=RULE_INK, line_pt=0.65,
             alpha_pct=90, radius=0.03, left_bar=None, top_bar=None, bar_w=0.048,
             shadow=True, shadow_alpha=14):
    sh = add_rect(slide, x, y, w, h, fill=fill, line=line, line_pt=line_pt,
                  radius=radius, alpha_pct=alpha_pct)
    if shadow:
        add_outer_shadow(sh, blur_pt=10, dist_pt=3, alpha_pct=shadow_alpha, angle_deg=90)
    if left_bar is not None:
        add_rect(slide, x, y, bar_w, h, fill=left_bar, line=None)
    if top_bar is not None:
        add_rect(slide, x, y, w, bar_w, fill=top_bar, line=None)
    return sh


def add_web_frame(slide, img_path: Path, x, y, inner_w: float, route_label: str = "/",
                  tabs: list[str] | None = None, active_tab: int = 0,
                  pad=0.035, top_bar_h=0.23, tab_bar_h=0.24,
                  shadow=True, shadow_alpha=24, caption: str | None = None,
                  caption_size=8.1, caption_color=MUTED_INK, line_color=AZURITE):
    """Deep azurite browser chrome with 3 mineral dots, route address bar & optional interactive tabs."""
    with Image.open(img_path) as im:
        iw, ih = im.size
    inner_h = inner_w * (ih / iw)
    extra_tab_h = tab_bar_h if tabs else 0.0
    outer_w = inner_w + 2 * pad
    outer_h = inner_h + 2 * pad + top_bar_h + extra_tab_h

    frame = add_rect(slide, x, y, outer_w, outer_h, fill=AZURITE, line=line_color,
                     line_pt=0.75, radius=0.018)
    if shadow:
        add_outer_shadow(frame, blur_pt=14, dist_pt=6, alpha_pct=shadow_alpha, angle_deg=90)

    # 3 mineral traffic dots (cinnabar, gold, malachite-jade)
    dot_y = y + top_bar_h / 2
    dot_cols = [CINNABAR, GOLD_BRIGHT, TEAL_BRIGHT]
    for i, dc in enumerate(dot_cols):
        add_circle(slide, x + pad + 0.10 + i * 0.11, dot_y, 0.056, fill=dc, line=None)

    # Route address bar inside chrome (anonymous path only, zero domain!)
    bar_x = x + pad + 0.46
    bar_w = max(0.8, outer_w - 2 * pad - 0.54)
    add_rect(slide, bar_x, y + 0.042, bar_w, top_bar_h - 0.084,
             fill=AZURITE_DARK, line=DARK_RULE, line_pt=0.45, radius=0.22)
    add_textbox(slide, bar_x + 0.09, y + 0.042, bar_w - 0.14, top_bar_h - 0.084,
                text=route_label, size=6.9, color=GOLD_BRIGHT,
                font_name=FONT_MONO, valign=MSO_ANCHOR.MIDDLE, line_spacing=1.0, word_wrap=False)

    # Optional interactive tab strip
    if tabs:
        ty = y + top_bar_h
        add_rect(slide, x + pad, ty, inner_w, tab_bar_h, fill=PAPER_TINT, line=None)
        tw = inner_w / len(tabs)
        for idx, label in enumerate(tabs):
            tx = x + pad + idx * tw
            is_act = (idx == active_tab)
            if is_act:
                add_rect(slide, tx, ty, tw, tab_bar_h, fill=PAPER_CARD, line=None)
                add_rect(slide, tx, ty + tab_bar_h - 0.028, tw, 0.028, fill=CINNABAR, line=None)
            add_textbox(slide, tx, ty, tw, tab_bar_h - 0.015, text=label,
                        size=7.4, color=AZURITE if is_act else MUTED_INK, bold=is_act,
                        align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, word_wrap=False)

    pic_y = y + top_bar_h + extra_tab_h + pad
    slide.shapes.add_picture(str(img_path), Inches(x + pad), Inches(pic_y),
                             width=Inches(inner_w), height=Inches(inner_h))
    if caption:
        add_textbox(slide, x, y + outer_h + 0.045, outer_w, 0.24,
                    text=caption, size=caption_size, color=caption_color,
                    align=PP_ALIGN.CENTER, line_spacing=1.10)
    return outer_w, outer_h


def add_phone_frame(slide, img_path: Path, x, y, inner_w: float, pad=0.075,
                    caption: str | None = None, caption_size=8.1, caption_color=MUTED_INK):
    """Sleek azurite-obsidian 390px phone mockup with notch & home gesture bar."""
    with Image.open(img_path) as im:
        iw, ih = im.size
    inner_h = inner_w * (ih / iw)
    outer_w = inner_w + 2 * pad
    top_notch = 0.07
    bot_chin = 0.09
    outer_h = inner_h + top_notch + bot_chin + pad
    frame = add_rect(slide, x, y, outer_w, outer_h, fill=AZURITE_DARK, line=AZURITE_MID,
                     line_pt=1.0, radius=0.075)
    add_outer_shadow(frame, blur_pt=16, dist_pt=7, alpha_pct=30, angle_deg=90)
    # earpiece notch
    add_rect(slide, x + (outer_w - 0.36) / 2, y + 0.036, 0.36, 0.022,
             fill=DARK_RULE, line=None, radius=0.5)
    slide.shapes.add_picture(str(img_path), Inches(x + pad), Inches(y + top_notch + pad * 0.4),
                             width=Inches(inner_w), height=Inches(inner_h))
    # bottom home indicator
    add_rect(slide, x + (outer_w - 0.56) / 2, y + outer_h - 0.048, 0.56, 0.020,
             fill=GOLD_BRIGHT, line=None, radius=0.5)
    if caption:
        add_textbox(slide, x - 0.14, y + outer_h + 0.048, outer_w + 0.28, 0.24,
                    text=caption, size=caption_size, color=caption_color,
                    align=PP_ALIGN.CENTER, line_spacing=1.10)
    return outer_w, outer_h


def add_fig_mat(slide, img_path: Path, x, y, w, h, pad=0.09, caption: str | None = None,
                caption_size=8.2, shadow=True, top_accent=AZURITE):
    cap_h = 0.25 if caption else 0.0
    box_h = h - cap_h
    mat = add_rect(slide, x, y, w, box_h, fill=WHITE, line=RULE_INK, line_pt=0.65, radius=0.016)
    if shadow:
        add_outer_shadow(mat, blur_pt=10, dist_pt=4, alpha_pct=14, angle_deg=90)
    if top_accent is not None:
        add_rect(slide, x, y, w, 0.030, fill=top_accent, line=None)
    with Image.open(img_path) as im:
        iw, ih = im.size
    avail_w = w - 2 * pad
    avail_h = box_h - 2 * pad - 0.03
    scale = min(avail_w / iw, avail_h / ih)
    dw, dh = iw * scale, ih * scale
    slide.shapes.add_picture(str(img_path), Inches(x + (w - dw) / 2),
                             Inches(y + 0.03 + (box_h - 0.03 - dh) / 2),
                             width=Inches(dw), height=Inches(dh))
    if caption:
        add_textbox(slide, x, y + box_h + 0.045, w, 0.22, text=caption,
                    size=caption_size, color=MUTED_INK, align=PP_ALIGN.CENTER, line_spacing=1.08)


def add_metric_bar(slide, x, y, w, h, ratio: float, fill=MALACHITE, track=TRACK_LIGHT):
    ratio = max(0.0, min(1.0, ratio))
    add_rect(slide, x, y, w, h, fill=track, line=None, radius=0.45)
    if ratio > 0.005:
        add_rect(slide, x, y, max(h, w * ratio), h, fill=fill, line=None, radius=0.45)


def add_chevron_node(slide, x, y, w, h, fill=AZURITE, is_first=False, line=None, line_pt=0.5,
                     alpha_pct=None):
    st = MSO_SHAPE.PENTAGON if is_first else MSO_SHAPE.CHEVRON
    sh = add_shape(slide, st, x, y, w, h, fill=fill, line=line, line_pt=line_pt,
                   alpha_pct=alpha_pct)
    if len(sh.adjustments) > 0:
        sh.adjustments[0] = 0.20 if w > 1.8 else 0.28
    return sh


def add_content_chrome(slide, chapter_idx: int, title: str, subtitle: str,
                       page_no: int, sub_crumb: str | None = None):
    """Unified Qinglv xuan scroll chrome with interactive 5-chapter web breadcrumb stepper."""
    bg_name = "bg_qinglv_content_a.jpg" if (page_no % 2 == 0) else "bg_qinglv_content_b.jpg"
    add_fullbleed_bg(slide, ASSETS / bg_name)

    # Dual top scroll-binding trim
    add_rect(slide, 0, 0, W_IN, 0.052, fill=AZURITE)
    add_rect(slide, 0, 0.052, W_IN, 0.016, fill=GOLD)

    cnum, ctitle, _, _, ccol = CHAPTERS[chapter_idx]
    # Left square chapter badge + interactive breadcrumb path
    add_num_badge(slide, 0.62, 0.19, cnum, size=0.26, fill=ccol, text_color=IVORY,
                  font_size=8.6, radius=0.16)
    crumb_segs = [
        ("知阅启思", 8.6, MUTED_INK, False, FONT_CN),
        ("  /  ", 8.4, RULE_INK, False, FONT_MONO),
        (f"{ctitle}", 8.8, ccol, True, FONT_CN),
    ]
    if sub_crumb:
        crumb_segs.extend([
            ("  /  ", 8.4, RULE_INK, False, FONT_MONO),
            (sub_crumb, 8.6, BODY_INK, False, FONT_CN),
        ])
    add_rich_para(slide, 0.98, 0.195, 5.20, 0.25, crumb_segs, valign=MSO_ANCHOR.MIDDLE, word_wrap=False)

    # Right interactive 5-chapter step bar (01─02─03─04─05)
    sx0 = 8.42
    step_gap = 1.02
    line_y = 0.32
    add_rule_h(slide, sx0 + 0.14, line_y, step_gap * 4 - 0.12, RULE_INK, thickness_in=0.012)
    for i, (num, cname, _, _, _) in enumerate(CHAPTERS):
        nx = sx0 + i * step_gap
        is_act = (i == chapter_idx)
        is_done = (i < chapter_idx)
        dot_fill = CINNABAR if is_act else (GOLD if is_done else PAPER_CARD)
        dot_line = CINNABAR if is_act else (GOLD if is_done else RULE_INK)
        add_circle(slide, nx + 0.08, line_y + 0.006, 0.135 if is_act else 0.095,
                   fill=dot_fill, line=dot_line, line_pt=0.9)
        lbl_col = CINNABAR if is_act else (AZURITE if is_done else MUTED_INK)
        add_textbox(slide, nx + 0.17, 0.21, 0.78, 0.22, text=cname,
                    size=7.4, color=lbl_col, bold=is_act, valign=MSO_ANCHOR.MIDDLE, word_wrap=False)

    # Main title with subtle left vertical seal marker (zero heavy underline)
    add_rect(slide, 0.62, 0.56, 0.06, 0.36, fill=ccol)
    add_textbox(slide, 0.78, 0.52, 11.90, 0.44, text=title,
                size=21.5, color=INK, bold=True, line_spacing=1.08)
    add_textbox(slide, 0.78, 0.98, 11.90, 0.28, text=subtitle,
                size=10.4, color=BODY_INK, line_spacing=1.15)
    add_rule_h(slide, 0.62, 1.32, 12.09, RULE_SOFT, thickness_in=0.012)

    # Footer hairline & page metadata
    add_rule_h(slide, 0.62, 7.03, 12.09, RULE_INK, thickness_in=0.010)
    add_textbox(slide, 0.62, 7.11, 9.40, 0.24,
                text="知阅启思 · 多模态课程文档智能研学平台  |  第二十届全国大学生软件创新大赛（赛题一 · 匿名评审版）",
                size=8.3, color=MUTED_INK)
    add_textbox(slide, 11.42, 7.11, 1.29, 0.24,
                text=f"{page_no:02d} / {TOTAL_SLIDES:02d}", size=9.2, color=AZURITE,
                bold=True, font_name=FONT_MONO, align=PP_ALIGN.RIGHT)


def set_cell_border(cell, top=None, bottom=None, left=None, right=None):
    tcPr = cell._tc.get_or_add_tcPr()
    for tag, spec in (("lnT", top), ("lnB", bottom), ("lnL", left), ("lnR", right)):
        for old in tcPr.findall(qn(f"a:{tag}")):
            tcPr.remove(old)
        ln = OxmlElement(f"a:{tag}")
        if spec is None:
            ln.set("w", "0")
            ln.append(OxmlElement("a:noFill"))
        else:
            hex_col, pt_w = spec
            ln.set("w", str(int(pt_w * 12700)))
            ln.set("cap", "flat")
            ln.set("cmpd", "sng")
            ln.set("algn", "ctr")
            sf = OxmlElement("a:solidFill")
            sc = OxmlElement("a:srgbClr")
            sc.set("val", hex_col)
            sf.append(sc)
            ln.append(sf)
        tcPr.append(ln)


# === Slide Builders ===
def build_p01_cover(prs: Presentation):
    """Approved Qinglv gold-leaf cover."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_fullbleed_bg(slide, ASSETS / "bg_qinglv_cover.jpg")

    add_rect(slide, 0, 0, W_IN, 0.055, fill=AZURITE)
    add_rect(slide, 0, 0.055, W_IN, 0.018, fill=GOLD)
    add_oriental_corners(slide, margin_x=0.46, margin_y=0.36, length=0.28, col_tl=GOLD, col_br=AZURITE)

    add_rule_v(slide, 0.72, 1.40, 4.18, GOLD, thickness_in=0.018)
    add_circle(slide, 0.729, 1.40, 0.08, fill=CINNABAR, line=None)
    add_circle(slide, 0.729, 5.58, 0.07, fill=AZURITE, line=None)

    add_rect(slide, 0.98, 1.32, 0.07, 0.28, fill=CINNABAR)
    add_textbox(slide, 1.16, 1.33, 5.60, 0.28,
                text="第二十届全国大学生软件创新大赛  ·  赛题一：AI 赋能学习生产力",
                size=10.2, color=AZURITE, bold=True, char_spacing=20, valign=MSO_ANCHOR.MIDDLE)

    add_textbox(slide, 0.94, 1.88, 3.60, 1.12,
                text="知阅启思", size=62, color=INK, bold=True,
                line_spacing=1.05, char_spacing=110)
    add_cinnabar_seal(slide, 4.60, 2.02, size=0.38, char="研")

    add_textbox(slide, 0.98, 3.06, 6.00, 0.46,
                text="面向移动终端的多模态课程文档智能研学平台",
                size=18.5, color=MALACHITE, bold=True, line_spacing=1.18)
    add_rule_h(slide, 0.98, 3.60, 0.80, GOLD, thickness_in=0.024)
    add_textbox(slide, 0.98, 3.80, 5.60, 0.86,
                text="打通手机拍卷脱敏、防幻觉双校验归因与 FSRS 间隔复习，\n将纸质试卷沉淀为可核查、可带走的个人认知档案。",
                size=12, color=BODY_INK, line_spacing=1.54)

    metrics = [
        ("34", " 学科", "11 门自建大学核心课", AZURITE),
        ("0.00%", "", "三层防幻觉越界引用", MALACHITE),
        ("524", " 项", "三端全栈自动化通过", CINNABAR),
    ]
    for i, (num, unit, lbl, col) in enumerate(metrics):
        cx = 0.98 + i * 1.92
        add_rect(slide, cx, 4.86, 1.74, 0.96, fill=PAPER, line=RULE_INK, line_pt=0.6, alpha_pct=86)
        add_rect(slide, cx, 4.86, 1.74, 0.036, fill=col)
        segs = [(num, 22, col, True, FONT_MONO)]
        if unit:
            segs.append((unit, 12.5, col, True, FONT_CN))
        add_rich_para(slide, cx + 0.14, 5.00, 1.48, 0.42, segs, valign=MSO_ANCHOR.BOTTOM, word_wrap=False)
        add_textbox(slide, cx + 0.14, 5.46, 1.48, 0.26, text=lbl, size=8.8, color=BODY_INK)

    band_y = 6.84
    add_rect(slide, 0, band_y, W_IN, H_IN - band_y, fill=AZURITE)
    add_rect(slide, 0, band_y, W_IN, 0.022, fill=GOLD)
    add_textbox(slide, 0.72, band_y + 0.16, 6.20, 0.34,
                text="区域赛 / 复赛答辩汇报（匿名评审版）",
                size=9.8, color=IVORY_SUB, valign=MSO_ANCHOR.MIDDLE)
    add_textbox(slide, 7.20, band_y + 0.16, 5.40, 0.34,
                text="光学矫正  ·  证据溯源  ·  先修推演  ·  间隔复习",
                size=9.8, color=GOLD_BRIGHT, align=PP_ALIGN.RIGHT,
                char_spacing=24, valign=MSO_ANCHOR.MIDDLE)


def build_p02_directory(prs: Presentation):
    """Approved split deep-azurite × xuan directory with interactive → navigation cues."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_fullbleed_bg(slide, ASSETS / "bg_qinglv_dir_right.jpg")

    panel_w = 4.45
    bg_left = ASSETS / "bg_qinglv_dir_left.jpg"
    if bg_left.exists():
        slide.shapes.add_picture(str(bg_left), Inches(0), Inches(0),
                                 width=Inches(panel_w), height=Inches(H_IN))
    else:
        add_rect(slide, 0, 0, panel_w, H_IN, fill=AZURITE)
    add_rule_v(slide, panel_w, 0, H_IN, GOLD, thickness_in=0.032)

    add_textbox(slide, 0.72, 1.38, 3.00, 0.28,
                text="CONTENTS", size=10, color=GOLD_BRIGHT, bold=True,
                font_name=FONT_MONO, char_spacing=220)
    add_textbox(slide, 0.70, 1.72, 2.40, 0.72,
                text="汇报目录", size=38, color=IVORY, bold=True, line_spacing=1.10)
    add_cinnabar_seal(slide, 3.12, 1.88, size=0.34, char="目")
    add_rule_h(slide, 0.72, 2.62, 0.56, GOLD_BRIGHT, thickness_in=0.032)
    add_textbox(slide, 0.72, 2.96, 3.22, 1.18,
                text="按“背景—功能—创新—\n技术工程—应用价值”递进，\n先看真实闭环，再证工程\n深度与落地价值。",
                size=12, color=IVORY, line_spacing=1.60)
    add_chip(slide, 0.72, 4.48, 1.66, 0.28, "全 11 路由覆盖", fill=AZURITE_MID, line=GOLD_BRIGHT,
             text_color=GOLD_BRIGHT, size=8.0, radius=0.16)
    add_chip(slide, 2.48, 4.48, 1.44, 0.28, "10 张实景截图", fill=AZURITE_MID, line=TEAL_BRIGHT,
             text_color=TEAL_BRIGHT, size=8.0, radius=0.16)
    add_rule_h(slide, 0.72, 6.22, 3.00, GOLD_BRIGHT, thickness_in=0.010)
    add_textbox(slide, 0.72, 6.40, 3.20, 0.28,
                text="共 20 页  ·  12 页核心正文  ·  6 分钟限时", size=9.4, color=IVORY, bold=True)

    add_rect(slide, panel_w + 0.03, 0, W_IN - panel_w - 0.03, 0.055, fill=AZURITE)

    list_x = 5.06
    list_w = 7.52
    y_start = 1.16
    row_h = 0.96
    row_gap = 0.12
    for idx, (num, title, sub, pages, accent) in enumerate(CHAPTERS):
        y0 = y_start + idx * (row_h + row_gap)
        add_card(slide, list_x, y0, list_w, row_h, fill=PAPER, line=RULE_INK, line_pt=0.6,
                 alpha_pct=88, radius=0.025, left_bar=accent, bar_w=0.068, shadow=True, shadow_alpha=12)
        add_textbox(slide, list_x + 0.26, y0 + 0.02, 0.80, row_h - 0.04,
                    text=num, size=27, color=accent, bold=True, font_name=FONT_MONO,
                    valign=MSO_ANCHOR.MIDDLE)
        add_textbox(slide, list_x + 1.18, y0 + 0.18, 4.40, 0.36,
                    text=title, size=18.5, color=INK, bold=True, line_spacing=1.10)
        add_textbox(slide, list_x + 1.18, y0 + 0.56, 4.50, 0.26,
                    text=sub, size=10.2, color=BODY_INK, line_spacing=1.10)
        add_textbox(slide, list_x + list_w - 1.60, y0 + 0.02, 1.02, row_h - 0.04,
                    text=pages, size=11.2, color=accent, bold=True, font_name=FONT_MONO,
                    align=PP_ALIGN.RIGHT, valign=MSO_ANCHOR.MIDDLE, char_spacing=24)
        # Subtle interactive arrow indicator
        add_textbox(slide, list_x + list_w - 0.50, y0 + 0.02, 0.34, row_h - 0.04,
                    text="→", size=14, color=accent, bold=True,
                    align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)

    add_textbox(slide, list_x, 7.00, 6.00, 0.24,
                text="知阅启思  ·  第二十届全国大学生软件创新大赛（赛题一）",
                size=8.6, color=BODY_INK)
    add_textbox(slide, 11.30, 7.00, 1.28, 0.24,
                text=f"02 / {TOTAL_SLIDES:02d}", size=9.2, color=AZURITE, bold=True,
                font_name=FONT_MONO, align=PP_ALIGN.RIGHT)


def build_divider(prs: Presentation, active_idx: int, title: str, lead: str,
                  page_no: int, bg_filename: str, tag_en: str):
    """Unified Qinglv chapter divider with unique painting, watermark numeral & 5-node azurite band."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_fullbleed_bg(slide, ASSETS / bg_filename)

    cnum, _, _, _, accent = CHAPTERS[active_idx]
    add_rect(slide, 0, 0, W_IN, 0.055, fill=AZURITE)
    add_rect(slide, 0, 0.055, W_IN, 0.018, fill=GOLD)
    add_oriental_corners(slide, margin_x=0.46, margin_y=0.36, length=0.28, col_tl=GOLD, col_br=AZURITE)

    # Vertical gold scroll accent & giant pale mineral watermark numeral
    add_rule_v(slide, 0.72, 1.62, 3.00, GOLD, thickness_in=0.018)
    add_textbox(slide, 0.84, 1.04, 4.60, 2.50,
                text=cnum, size=170, color=GHOST_GREEN, bold=True,
                font_name=FONT_MONO, line_spacing=0.95)

    # Crisp chapter eyebrow + dual accent rule
    add_textbox(slide, 1.00, 1.88, 5.20, 0.28,
                text=f"CHAPTER {cnum}  ·  {tag_en}", size=10, color=CINNABAR, bold=True,
                font_name=FONT_MONO, char_spacing=155)
    add_rule_h(slide, 1.00, 2.30, 0.48, CINNABAR, thickness_in=0.032)
    add_rule_h(slide, 1.56, 2.30, 0.24, GOLD, thickness_in=0.032)

    add_textbox(slide, 0.96, 2.58, 6.20, 0.94,
                text=title, size=49, color=INK, bold=True, line_spacing=1.10, char_spacing=55)
    add_textbox(slide, 1.00, 3.68, 5.60, 0.96,
                text=lead, size=13.5, color=BODY_INK, line_spacing=1.58)

    # Bottom chapter range indicator chip
    pages_rng = CHAPTERS[active_idx][3]
    add_chip(slide, 1.00, 4.92, 1.88, 0.30, f"本节页码  P{pages_rng}",
             fill=PAPER_CARD, line=accent, text_color=accent, size=8.6, radius=0.16, alpha_pct=90)

    # Deep azurite 5-node progress footer band
    band_y = 6.52
    add_rect(slide, 0, band_y, W_IN, H_IN - band_y, fill=AZURITE)
    add_rect(slide, 0, band_y, W_IN, 0.022, fill=GOLD)
    track_y = band_y + 0.34
    add_rule_h(slide, 1.00, track_y, 7.60, AZURITE_MID, thickness_in=0.015)
    step = 7.60 / 4.0
    for i, (num, cname, _, _, _) in enumerate(CHAPTERS):
        nx = 1.00 + i * step
        is_act = (i == active_idx)
        is_done = (i < active_idx)
        add_circle(slide, nx, track_y + 0.007, 0.16 if is_act else 0.105,
                   fill=CINNABAR if is_act else (GOLD if is_done else AZURITE),
                   line=GOLD_BRIGHT if is_act else GOLD, line_pt=1.0)
        add_textbox(slide, nx - 0.56, track_y + 0.17, 1.12, 0.24,
                    text=f"{num} {cname}", size=8.6,
                    color=GOLD_BRIGHT if is_act else (IVORY if is_done else IVORY_SUB),
                    bold=is_act, align=PP_ALIGN.CENTER)
    add_textbox(slide, 11.20, band_y + 0.32, 1.48, 0.28,
                text=f"{page_no:02d} / {TOTAL_SLIDES:02d}", size=10, color=GOLD_BRIGHT,
                bold=True, font_name=FONT_MONO, align=PP_ALIGN.RIGHT)


def build_p04_background(prs: Presentation):
    """P04: Left interactive vertical timeline spine (01–04 + chips) + right 4-col native table."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_content_chrome(
        slide, 0,
        "纸质试卷复盘的四层断层与工具能力对照",
        "扫题工具只管提字，对话模型只管单次作答，错题本只管静态归档，缺少“可核对学习档案”闭环。",
        4, sub_crumb="痛点与对照",
    )

    # Left vertical spine timeline
    spine_x = 0.84
    add_rule_v(slide, spine_x, 1.88, 3.88, GOLD, thickness_in=0.018)
    pains = [
        ("01", "拍得下来，理不出来", "结构断层", AZURITE,
         "双栏排版、行间公式、手写作答与红笔批改混印一页，纯文本导出揉乱结构，回查仍靠人工裁剪。"),
        ("02", "问得出来，信不过也留不住", "可信断层", CINNABAR,
         "对话大模型单次孤立、不留原卷坐标；面对模糊手写或冷门专业课易顺错推导或脱离大纲依据。"),
        ("03", "改完一遍，下次依然丢分", "诊断断层", MALACHITE,
         "常规错题本依赖手工标签，难区分当前公式漏记还是上游先修欠账，考前难以合理排序复习。"),
        ("04", "资料割裂，切换成本高", "资产断层", GOLD,
         "原卷在相册、笔记在 Obsidian、问答在聊天窗口、卡片在 Anki，学习资产分散难以互通带走。"),
    ]
    for i, (num, head, chip_txt, col, desc) in enumerate(pains):
        y0 = 1.56 + i * 1.22
        add_circle(slide, spine_x + 0.009, y0 + 0.24, 0.34, fill=col, line=PAPER, line_pt=2.0)
        add_textbox(slide, spine_x - 0.16, y0 + 0.09, 0.34, 0.30,
                    text=num, size=9, color=IVORY, bold=True, font_name=FONT_MONO,
                    align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        # Translucent mini row card
        add_card(slide, 1.14, y0, 4.30, 1.06, fill=PAPER_CARD, line=RULE_SOFT,
                 line_pt=0.6, alpha_pct=90, radius=0.04, left_bar=col, bar_w=0.04, shadow=True, shadow_alpha=10)
        add_textbox(slide, 1.30, y0 + 0.10, 3.00, 0.28, text=head, size=11.6, color=INK, bold=True)
        add_chip(slide, 4.44, y0 + 0.12, 0.84, 0.22, chip_txt,
                 fill=CINN_WASH if col == CINNABAR else (TEAL_WASH if col == MALACHITE else (GOLD_WASH if col == GOLD else AZURITE_WASH)),
                 line=col, text_color=col, size=7.2, line_pt=0.45)
        add_textbox(slide, 1.30, y0 + 0.42, 4.00, 0.56, text=desc, size=9.1, color=BODY_INK, line_spacing=1.32)

    # Bottom-left赛题呼应 strip
    add_card(slide, 0.62, 6.46, 4.82, 0.42, fill=AZURITE, line=None, radius=0.06, shadow=False)
    add_rect(slide, 0.62, 6.46, 0.06, 0.42, fill=GOLD)
    add_textbox(slide, 0.80, 6.46, 4.54, 0.42,
                text="呼应赛题一 → 走出一次性对话框，把知情权与控制权留在人手里",
                size=8.6, color=IVORY, bold=True, valign=MSO_ANCHOR.MIDDLE)

    # Right crisp 4-col native comparison table
    add_rich_para(slide, 5.72, 1.50, 6.98, 0.26, [
        ("表 1  ", 9.8, CINNABAR, True, FONT_MONO),
        ("现有主流学习工具处理路径与知阅启思的能力对照", 9.8, AZURITE, True, FONT_CN),
    ])

    rows, cols = 5, 4
    tbl_shape = slide.shapes.add_table(rows, cols, Inches(5.72), Inches(1.86),
                                       Inches(6.98), Inches(4.58))
    tbl = tbl_shape.table
    for c, w in enumerate([1.36, 1.72, 1.74, 2.16]):
        tbl.columns[c].width = Inches(w)

    data = [
        ["能力维度", "扫描 / OCR 软件", "通用多模态对话", "知阅启思（本项目）"],
        ["原卷结构与\n像素定位", "输出整页纯文本，\n难区分题干、作答\n与红笔批改", "口头解释单题，\n不留题框坐标，\n回查需翻相册", "自动双栏切分与\nBBox 坐标锚定，\n点击错因高亮原卷"],
        ["解析依据与\n防幻觉约束", "无学科知识映射\n与错因诊断能力", "自由生成，冷门\n专业课易跨纲\n编造参考依据", "34 学科分片约束，\n引用 ID 闭合 + 语义\n支撑双校验"],
        ["识别误差与\n人工控制权", "公式乱码需全文\n通读手动修正", "易顺着误识别的\n题干继续推导，\n掩盖上游错误", "低置信显式标黄，\n双候选 LaTeX 校对\n与免 OCR 重归因"],
        ["根因溯源与\n持续复习", "导出即结束，无\n跨周期学情状态", "各次聊天孤立，\n难沉淀复习队列\n与成长曲线", "贝叶斯掌握度 + 3 层\n先修 + FSRS + PDF/\nObsidian/Anki 导出"],
    ]

    tbl.rows[0].height = Inches(0.60)
    for r in range(1, rows):
        tbl.rows[r].height = Inches(0.995)

    for r in range(rows):
        for c in range(cols):
            cell = tbl.cell(r, c)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.10)
            cell.margin_right = Inches(0.10)
            cell.margin_top = Inches(0.06)
            cell.margin_bottom = Inches(0.06)
            cell.fill.solid()
            if r == 0:
                cell.fill.fore_color.rgb = MALACHITE if c == 3 else AZURITE
                set_cell_border(cell, bottom=("DFC18A", 1.25), left=("FFFFFF", 0.5) if c == 3 else None)
            else:
                if c == 3:
                    cell.fill.fore_color.rgb = TEAL_WASH
                    set_cell_border(cell, bottom=("D5CCBD", 0.75), left=("1D6A62", 1.75))
                else:
                    cell.fill.fore_color.rgb = PAPER_CARD if r % 2 == 1 else PAPER_TINT
                    set_cell_border(cell, bottom=("D5CCBD", 0.75))

            tf = cell.text_frame
            tf.word_wrap = True
            for li, line in enumerate(data[r][c].split("\n")):
                p = tf.paragraphs[0] if li == 0 else tf.add_paragraph()
                p.alignment = PP_ALIGN.CENTER if r == 0 else PP_ALIGN.LEFT
                p.line_spacing = 1.22
                enable_cjk_kinsoku(p)
                run = p.add_run()
                run.text = line
                if r == 0:
                    set_run_font(run, 10.2, IVORY, bold=True)
                elif c == 0:
                    set_run_font(run, 9.6, AZURITE, bold=True)
                elif c == 3:
                    set_run_font(run, 9.4, INK, bold=(li == 0))
                else:
                    set_run_font(run, 9.2, BODY_INK, bold=False)

    # Interactive legend bar underneath table
    add_chip(slide, 5.72, 6.56, 1.38, 0.28, "核心优势列 → 知阅启思",
             fill=TEAL_WASH, line=MALACHITE, text_color=MALACHITE, size=7.4)
    add_textbox(slide, 7.22, 6.56, 5.48, 0.28,
                text="4 大关键维度全部具备工程实现与实测证据支撑，拒绝概念拼接。",
                size=8.6, color=MUTED_INK, valign=MSO_ANCHOR.MIDDLE)


def build_p06_upload_mobile(prs: Presentation):
    """P06: Core Feature 1 — Mobile-first capture, OpenCV desensitization & dual-mode routing."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_content_chrome(
        slide, 1,
        "移动优先采集、光学脱敏与快/精双档解析",
        "面向随身拍卷场景设计三端自适应入口，拍摄即完成 EXIF 剥离、透视矫正与八态透明异步调度。",
        6, sub_crumb="采集与脱敏 (/upload)",
    )

    # Left: 390px mobile phone mockup (proportioned cleanly above chips)
    add_phone_frame(
        slide, SHOTS / "10_mobile_upload.png", x=0.68, y=1.48, inner_w=1.96,
        caption="移动端 390px 拍卷入口（底部 5 槽）", caption_size=7.9,
    )
    # Micro status chips directly beneath phone caption with generous air
    add_chip(slide, 0.62, 6.46, 1.08, 0.25, "PWA 自适应", fill=TEAL_WASH, line=MALACHITE,
             text_color=MALACHITE, size=7.2)
    add_chip(slide, 1.78, 6.46, 1.12, 0.25, "Android 壳", fill=GOLD_WASH, line=GOLD,
             text_color=GOLD_CHEV, size=7.2)

    # Center top: Desktop upload bench browser frame
    add_web_frame(
        slide, SHOTS / "03_upload.png", x=3.34, y=1.54, inner_w=4.42,
        route_label="/upload  ·  双档解析与八态任务队列",
        pad=0.032, top_bar_h=0.22,
        caption="桌面端上传与快/精引擎选择台（PDF 页范围 · 压缩 · 去重）", caption_size=8.0,
    )

    # Center bottom: Authentic real paper original -> OpenCV corrected scan
    y_pair = 4.74
    img_w = 1.24
    add_card(slide, 3.34, y_pair - 0.14, 4.48, 2.15, fill=PAPER_CARD, line=RULE_INK,
             line_pt=0.6, alpha_pct=92, radius=0.03, left_bar=MALACHITE, bar_w=0.04, shadow=True, shadow_alpha=12)
    add_rect(slide, 3.68, y_pair, img_w + 0.06, img_w / 0.724 + 0.06, fill=WHITE, line=RULE_INK, line_pt=0.6)
    slide.shapes.add_picture(str(SAMPLES / "college-math-real.png"),
                             Inches(3.71), Inches(y_pair + 0.03),
                             width=Inches(img_w), height=Inches(img_w / 0.724))
    add_textbox(slide, 3.55, y_pair + 1.79, 1.56, 0.20,
                text="手机实拍原图", size=7.8, color=MUTED_INK, align=PP_ALIGN.CENTER)

    arr = add_shape(slide, MSO_SHAPE.RIGHT_ARROW, 5.26, y_pair + 0.68, 0.42, 0.22, fill=MALACHITE)
    add_textbox(slide, 5.04, y_pair + 0.94, 0.86, 0.34,
                text="195.33 ms\n均值耗时", size=7.5, color=MALACHITE, bold=True,
                align=PP_ALIGN.CENTER, font_name=FONT_MONO, line_spacing=1.12)

    add_rect(slide, 6.08, y_pair, img_w + 0.06, img_w / 0.724 + 0.06, fill=WHITE, line=MALACHITE, line_pt=1.0)
    slide.shapes.add_picture(str(SAMPLES / "college-math-real-processed.png"),
                             Inches(6.11), Inches(y_pair + 0.03),
                             width=Inches(img_w), height=Inches(img_w / 0.724))
    add_textbox(slide, 5.88, y_pair + 1.79, 1.72, 0.20,
                text="OpenCV 矫正与光照归一", size=7.8, color=MALACHITE, bold=True, align=PP_ALIGN.CENTER)

    # Right column: 3 crisp numbered interactive feature cards
    rx = 8.18
    rw = 4.53
    specs = [
        ("01", "三端自适应与原生壳", AZURITE, ["PWA 轻提示", "Capacitor"],
         "同一套 Vue 3 应用按视口分流：手机端(≤640px)底部 5 槽与快门，平板端(≤1024px)内置演算草稿板，桌面端展开双栏看片台。已落库 Capacitor Android 壳，接入深色状态栏、触觉与双击返回。"),
        ("02", "隐私剥离与光学预处理", MALACHITE, ["EXIF 剥离", "30 天 TTL"],
         "支持 JPG/PNG/PDF(≤20MB、≤50页)页范围选裁、SHA-256 去重与无损压缩；服务端剥离定位元数据，OpenCV 矫正并对标准页眉姓名与密封线物理遮罩（实测 72,140 暗色像素，30 天定时清理）。"),
        ("03", "快/精双档与八态透明队列", GOLD, ["MinerU 可选", "八态队列"],
         "印刷体日常卷走快档（本地 RapidOCR 秒级），复杂手写/多行公式切精档（逐题 VLM + 可选 MinerU 2.7.6）；Redis + Celery 双队列实时推送八态进度，异常保留原因并支持免重识续跑归因。"),
    ]
    sy = 1.54
    for i, (num, head, col, chips, body) in enumerate(specs):
        add_card(slide, rx, sy, rw, 1.62, fill=PAPER_CARD, line=RULE_INK, line_pt=0.6,
                 alpha_pct=92, radius=0.03, left_bar=col, bar_w=0.052, shadow=True, shadow_alpha=12)
        add_num_badge(slide, rx + 0.16, sy + 0.15, num, size=0.26, fill=col, font_size=8.4)
        add_textbox(slide, rx + 0.49, sy + 0.14, 2.24, 0.28, text=head,
                    size=11.0, color=INK, bold=True, valign=MSO_ANCHOR.MIDDLE, word_wrap=False)
        cx_chip = rx + rw - 0.12
        for ct in reversed(chips):
            cw = max(0.72, len(ct) * 0.105 + 0.16)
            cx_chip -= cw
            add_chip(slide, cx_chip, sy + 0.17, cw, 0.22, ct,
                     fill=AZURITE_WASH if col == AZURITE else (TEAL_WASH if col == MALACHITE else GOLD_WASH),
                     line=col, text_color=GOLD_CHEV if col == GOLD else col, size=6.8, line_pt=0.45)
            cx_chip -= 0.06
        add_textbox(slide, rx + 0.16, sy + 0.50, rw - 0.30, 1.00, text=body,
                    size=9.1, color=BODY_INK, line_spacing=1.35)
        sy += 1.76


def build_p07_attribution_bench(prs: Presentation):
    """P07: Core Feature 2 — Cinema attribution bench with interactive tab chrome + 3 numbered cards."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_content_chrome(
        slide, 1,
        "试卷归因台：像素回溯、双候选校对与防剧透微测",
        "把每一条错因结论向上锚定到原卷题框、向下绑定教材知识卡片原文，确保每一步都可核查、可修正。",
        7, sub_crumb="归因与校对 (/task/:id)",
    )

    # Left 62%: browser frame with interactive tab bar
    add_web_frame(
        slide, SHOTS / "02_task_detail.png", x=0.62, y=1.52, inner_w=7.30,
        route_label="/task/106  ·  《高等数学 a-2》归因工作台",
        tabs=["弹性卷帘", "BBox 微调", "双候选校对", "变式微测", "苏格拉底"],
        active_tab=0, pad=0.04, top_bar_h=0.22, tab_bar_h=0.24,
        caption="实景界面：左卷原图/矫正卷帘 + BBox 锚定 + 右侧双校验引用闭合徽标与卡片原文抽屉",
        caption_size=8.0,
    )

    # 3 crisp metric chips below screenshot
    badges = [
        ("100%", "引用 ID 闭合率", MALACHITE, TEAL_WASH),
        ("0.912", "语义支撑下界示例", AZURITE, AZURITE_WASH),
        ("可交互微调", "题框 BBox 定位", GOLD, GOLD_WASH),
    ]
    by = 6.55
    for i, (val, lbl, col, wash) in enumerate(badges):
        bx = 0.62 + i * 2.48
        add_card(slide, bx, by, 2.34, 0.36, fill=wash, line=col, line_pt=0.55,
                 alpha_pct=96, radius=0.14, shadow=False)
        add_rich_para(slide, bx + 0.12, by, 2.10, 0.36, [
            (val, 10.6, col, True, FONT_MONO if i < 2 else FONT_CN),
            (f"  {lbl}", 8.1, INK, False, FONT_CN),
        ], align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, word_wrap=False)

    # Right 34%: 3 numbered interactive cards
    rx = 8.26
    rw = 4.45
    items = [
        ("01", "像素回溯与卡片原文核对", MALACHITE, "原卷 → 卡片",
         "左卷右诊实时联动，点击题号或错因高亮原卷 BBox 区域。展开引用角标弹出教材知识卡片原文抽屉；支持弹性卷帘复核脱敏范围，弱证据自动拒答转人工复核。"),
        ("02", "双候选校对与免 OCR 重归因", AZURITE, "事务替换",
         "低置信区域显式标黄，支持双候选 LaTeX 实时预览校对并保留原始留档。修正题干或判分后触发免 OCR 重归因，按执行轮次加行锁并事务级替换派生表。"),
        ("03", "三档变式与防剧透苏格拉底", CINNABAR, "0.8 / 1.0 / 1.2",
         "按基础复现（0.80）、条件逆向（1.00）、易错防坑（1.20）生成变式并由服务端批改回写；原卷无可靠标答时标为待人工复核，内置多轮防剧透启发导师。"),
    ]
    sy = 1.54
    for i, (num, head, col, chip_txt, body) in enumerate(items):
        add_card(slide, rx, sy, rw, 1.62, fill=PAPER_CARD, line=RULE_INK, line_pt=0.6,
                 alpha_pct=92, radius=0.03, left_bar=col, bar_w=0.052, shadow=True, shadow_alpha=12)
        add_num_badge(slide, rx + 0.16, sy + 0.16, num, size=0.28, fill=col, font_size=8.6)
        add_textbox(slide, rx + 0.52, sy + 0.14, 2.74, 0.30, text=head,
                    size=11.5, color=INK, bold=True, valign=MSO_ANCHOR.MIDDLE)
        add_chip(slide, rx + rw - 1.12, sy + 0.18, 0.96, 0.22, chip_txt,
                 fill=TEAL_WASH if col == MALACHITE else (AZURITE_WASH if col == AZURITE else CINN_WASH),
                 line=col, text_color=col, size=6.9, line_pt=0.45)
        add_textbox(slide, rx + 0.16, sy + 0.54, rw - 0.30, 0.96, text=body,
                    size=9.2, color=BODY_INK, line_spacing=1.36)
        sy += 1.78


def build_p08_dashboard_loop(prs: Presentation):
    """P08: Core Feature 3 — Dashboard + Mobile companion + 3-step horizontal chevron cognitive loop."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_content_chrome(
        slide, 1,
        "学情诊断看板、3 层先修沙盘与跨卷成长追踪",
        "每一次批改、人工校对与变式得分都会实时重算掌握度分布、ECE 校准误差与先修补习优先级。",
        8, sub_crumb="诊断与沙盘 (/dashboard · /history)",
    )

    # Top left: Dashboard web frame (generous breathing air above chevron band)
    add_web_frame(
        slide, SHOTS / "04_dashboard.png", x=0.62, y=1.46, inner_w=5.64,
        route_label="/dashboard  ·  掌握度 · 三维星图 · 错因环图 · 90 天热力",
        pad=0.035, top_bar_h=0.22,
        caption="全学段学情诊断台：掌握度分布、章节柱图、错因环图与今日行动推荐", caption_size=8.0,
    )

    # Top center: 390px Mobile companion
    add_phone_frame(
        slide, SHOTS / "09_mobile_dashboard.png", x=6.84, y=1.48, inner_w=1.54,
        caption="390px 随身看板", caption_size=7.9,
    )

    # Top right: /history & high-leverage formula card
    fx = 8.94
    fw = 3.77
    add_card(slide, fx, 1.48, fw, 3.78, fill=PAPER_CARD, line=RULE_INK, line_pt=0.65,
             alpha_pct=92, radius=0.03, top_bar=GOLD, bar_w=0.04, shadow=True, shadow_alpha=12)
    add_chip(slide, fx + 0.18, 1.68, 1.06, 0.22, "/history 台账",
             fill=GOLD_WASH, line=GOLD, text_color=GOLD_CHEV, size=7.2, font_name=FONT_MONO)
    add_chip(slide, fx + 1.32, 1.68, 1.16, 0.22, "指纹缓存对比",
             fill=TEAL_WASH, line=MALACHITE, text_color=MALACHITE, size=7.2)
    add_textbox(slide, fx + 0.18, 2.00, fw - 0.36, 0.30,
                text="跨卷成长与历史台账", size=12.2, color=INK, bold=True)
    add_textbox(slide, fx + 0.18, 2.34, fw - 0.36, 1.08,
                text="支持 /history 历史检索、筛选、重跑归因与级联删除。\n通过多卷指纹缓存将横向成长对比压缩至毫秒级，叠加 90 天活跃热力图追踪冲刺节律。",
                size=9.1, color=BODY_INK, line_spacing=1.38)
    add_rule_h(slide, fx + 0.18, 3.52, fw - 0.36, RULE_INK, thickness_in=0.010)
    add_textbox(slide, fx + 0.18, 3.64, fw - 0.36, 0.22,
                text="高杠杆靶点排序公式", size=9.0, color=AZURITE, bold=True)
    add_rect(slide, fx + 0.18, 3.92, fw - 0.36, 0.62, fill=AZURITE_WASH, line=AZURITE_MID,
             line_pt=0.5, radius=0.08)
    add_textbox(slide, fx + 0.26, 3.98, fw - 0.52, 0.50,
                text="L(k) = (1 − M(k))\n     × (1 + 0.35 · D_out(k))",
                size=9.0, color=AZURITE, bold=True, font_name=FONT_MONO, line_spacing=1.28)
    add_textbox(slide, fx + 0.18, 4.64, fw - 0.36, 0.46,
                text="综合未掌握度与先修出度，优先攻克影响全局的根节点 →",
                size=8.4, color=MUTED_INK, line_spacing=1.30)

    # Bottom: 3-step horizontal CHEVRON cognitive loop (shifted down cleanly)
    by = 5.72
    add_textbox(slide, 0.62, by - 0.24, 5.0, 0.20,
                text="认知状态更新闭环  ·  每次交互实时重算", size=8.6, color=AZURITE, bold=True)
    steps = [
        ("STEP 01", "事务写回学习证据", AZURITE,
         "原卷红笔判分（对 0.90 / 半对 0.45 / 错 0.20）、人工校对改分与变式成绩写入统一档案表。"),
        ("STEP 02", "贝叶斯平滑 + ECE 校准", MALACHITE,
         "首观引入贝叶斯先验防错 1 题跌零，后续指数滑动更新，并输出分箱校准误差 ECE。"),
        ("STEP 03", "3 层先修反事实沙盘", GOLD_CHEV,
         "沿有向先修图执行 ≤3 层 BFS 溯源；模拟将先修补至 80% 时下游考点的预期增益。"),
    ]
    cw = 4.04
    overlap = -0.02
    for i, (tag, head, col, desc) in enumerate(steps):
        sx = 0.62 + i * (cw + overlap)
        add_chevron_node(slide, sx, by, cw + (0.06 if i < 2 else 0.0), 1.12,
                         fill=col, is_first=(i == 0))
        left_pad = 0.22 if i == 0 else 0.42
        add_textbox(slide, sx + left_pad, by + 0.11, cw - left_pad - 0.34, 0.19,
                    text=tag, size=8.0, color=IVORY if i == 2 else GOLD_BRIGHT, bold=True, font_name=FONT_MONO)
        add_textbox(slide, sx + left_pad, by + 0.30, cw - left_pad - 0.34, 0.25,
                    text=head, size=11.2, color=IVORY, bold=True)
        add_textbox(slide, sx + left_pad, by + 0.57, cw - left_pad - 0.34, 0.46,
                    text=desc, size=8.3, color=IVORY_SUB, line_spacing=1.26)


def build_p09_knowledge_export(prs: Presentation):
    """P09: Core Feature 4 — 2×2 Gallery of remaining 4 shots + deep-azurite Zero-Lock Export Column."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_content_chrome(
        slide, 1,
        "双链知识库、可控对话、画像与零锁定复习导出",
        "把课堂笔记、学科提问、五维画像、间隔调度与数据主权收拢到同一套可随时带走的知识资产网络。",
        9, sub_crumb="知识 · 对话 · 画像 · 复习",
    )

    # Left 64%: Crisp 2×2 web gallery (ALL 4 remaining desktop shots, exact 1.714 ratio!)
    gallery = [
        (SHOTS / "05_knowledge.png", "/knowledge  ·  34 学科双链知识库",
         "手写笔记拍图生成 [[Wikilink]] 并汇入 3D 知识星图"),
        (SHOTS / "06_chat.png", "/chat  ·  AI 学科对话与三档滑杆",
         "快速点拨/启发引导/深度拆解 + 自动路由 + 卡片编号"),
        (SHOTS / "07_profile.png", "/profile  ·  五维认知画像",
         "概念/运算/迁移/基础/保持雷达 + 7 日攻坚打卡"),
        (SHOTS / "08_review.png", "/review  ·  FSRS 今日复习队列",
         "幂律遗忘曲线 R(t)=(1+t/9S)⁻¹ 与 14 日留存预测"),
    ]
    inner_w = 3.58
    gx0, gy0 = 0.62, 1.50
    col_gap = 0.24
    row_gap = 0.14
    cell_w = inner_w + 0.06
    cell_h = inner_w / 1.714 + 0.06 + 0.20 + 0.27  # ~2.62

    for idx, (img, route, desc) in enumerate(gallery):
        col_i = idx % 2
        row_i = idx // 2
        cx = gx0 + col_i * (cell_w + col_gap)
        cy = gy0 + row_i * (cell_h + row_gap)
        add_web_frame(
            slide, img, x=cx, y=cy, inner_w=inner_w,
            route_label=route, pad=0.03, top_bar_h=0.20,
            shadow=True, shadow_alpha=18,
            caption=desc, caption_size=7.6, caption_color=INK,
        )

    # Right 31%: Deep Azurite Zero-Lock Export & Ecosystem Column
    ex = 8.46
    ew = 4.25
    eh = 5.36
    panel = add_card(slide, ex, 1.50, ew, eh, fill=AZURITE, line=None,
                     alpha_pct=100, radius=0.024, top_bar=GOLD, bar_w=0.045,
                     shadow=True, shadow_alpha=24)
    add_textbox(slide, ex + 0.26, 1.72, ew - 0.52, 0.22,
                text="ZERO-LOCK ECOSYSTEM", size=8.0, color=GOLD_BRIGHT, bold=True,
                font_name=FONT_MONO, char_spacing=150)
    add_textbox(slide, ex + 0.26, 1.94, ew - 0.52, 0.34,
                text="数据主权与零锁定导出中心", size=14.2, color=IVORY, bold=True)
    add_rule_h(slide, ex + 0.26, 2.34, 0.52, CINNABAR, thickness_in=0.028)

    items = [
        ("01", "Obsidian 双向同步", "路径穿越防御", TEAL_BRIGHT,
         "一键导出 5 目录 Vault ZIP，支持受控本地增量双向同步，完整保留学生手写批注区。"),
        ("02", "A4 打印错题卷 PDF", "/report/:taskId", GOLD_BRIGHT,
         "PDFBox 排版黑白复习卷，内置 ZXing 二维码扫码直达原题归因页。"),
        ("03", "标准 Anki .apkg 卡包", "SQLite 通用", TEAL_BRIGHT,
         "直接导出标准 Anki 卡包与 Markdown 笔记，学习资产 100% 归属学生自由迁移。"),
        ("04", "语音输入与多轮对话", "学科自动路由", GOLD_BRIGHT,
         "对话支持语音输入、三档深度滑杆与学科自动路由，每条回答附教材卡片编号。"),
    ]
    iy = 2.52
    for i, (num, head, chip_txt, col, desc) in enumerate(items):
        add_num_badge(slide, ex + 0.26, iy + 0.04, num, size=0.25, fill=AZURITE_MID,
                      text_color=col, font_size=8.0)
        add_textbox(slide, ex + 0.58, iy + 0.02, 2.28, 0.26,
                    text=head, size=10.6, color=IVORY, bold=True, valign=MSO_ANCHOR.MIDDLE)
        add_chip(slide, ex + ew - 1.24, iy + 0.05, 1.00, 0.20, chip_txt,
                 fill=AZURITE_DARK, line=col, text_color=col, size=6.5, line_pt=0.45)
        add_textbox(slide, ex + 0.26, iy + 0.34, ew - 0.52, 0.54,
                    text=desc, size=8.4, color=IVORY_SUB, line_spacing=1.30)
        if i < 3:
            add_rule_h(slide, ex + 0.26, iy + 0.94, ew - 0.52, DARK_RULE, thickness_in=0.008)
        iy += 1.02

    # Bottom export summary bar
    add_rect(slide, ex + 0.24, 6.46, ew - 0.48, 0.28, fill=AZURITE_DARK, line=GOLD, line_pt=0.5, radius=0.14)
    add_textbox(slide, ex + 0.24, 6.46, ew - 0.48, 0.28,
                text="PDF  ·  Markdown  ·  Obsidian Vault  ·  Anki .apkg  →",
                size=7.6, color=GOLD_BRIGHT, bold=True, font_name=FONT_MONO,
                align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)


def build_p11_innovation_paradigm(prs: Presentation):
    """P11: Core Innovation 1 — Paradigm & Experience innovation + HomeView browser showcase."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_content_chrome(
        slide, 2,
        "范式创新与体验设计创新：走出对话框，掌控权留给人",
        "创新不止于底层算法——从产品范式、免登录首屏入口到人机共治交互，全面契合赛题一核心要求。",
        11, sub_crumb="范式与体验创新",
    )

    lx = 0.62
    lw = 5.46
    pillars = [
        ("01", "范式创新 · 证据可回查认知档案", AZURITE, "档案主轴",
         "打破“拍照搜题 / 聊天问答”碎片模式，以“任务—页图—题目—考点—卡片—复习”为持久主轴；结论双向溯源，资产自由带走。"),
        ("02", "入口创新 · 光学暗室免登录灯箱", MALACHITE, "零墙体验",
         "摒弃打开网址即弹出登录墙的做法，访客免登录即可拖动实拍高数卷帘并点击题框验证 KaTeX 公式、知识卡片与 3 层先修链，直观感知价值。"),
        ("03", "体验创新 · 三端原生感与人机共治", CINNABAR, "人工兜底",
         "同一套应用分流手机 390px（含 Capacitor 原生状态栏/触觉/返回键）、平板草稿板与桌面看片台；低置信显式标黄、双候选校对与三档滑杆将决策权留给人。"),
    ]
    sy = 1.54
    for i, (num, head, col, ctxt, body) in enumerate(pillars):
        add_card(slide, lx, sy, lw, 1.38, fill=PAPER_CARD, line=RULE_INK, line_pt=0.6,
                 alpha_pct=92, radius=0.03, left_bar=col, bar_w=0.052, shadow=True, shadow_alpha=11)
        add_num_badge(slide, lx + 0.16, sy + 0.16, num, size=0.30, fill=col, font_size=9.2)
        add_textbox(slide, lx + 0.56, sy + 0.15, 3.70, 0.30, text=head,
                    size=12.0, color=INK, bold=True, valign=MSO_ANCHOR.MIDDLE)
        add_chip(slide, lx + lw - 1.02, sy + 0.19, 0.84, 0.22, ctxt,
                 fill=AZURITE_WASH if col == AZURITE else (TEAL_WASH if col == MALACHITE else CINN_WASH),
                 line=col, text_color=col, size=7.0, line_pt=0.45)
        add_textbox(slide, lx + 0.56, sy + 0.52, lw - 0.74, 0.74, text=body,
                    size=9.4, color=BODY_INK, line_spacing=1.35)
        sy += 1.52

    # Right browser window of HomeView
    add_web_frame(
        slide, SHOTS / "01_home.png", x=6.38, y=1.56, inner_w=6.24,
        route_label="/  ·  知阅启思免登录光学暗室首页",
        pad=0.04, top_bar_h=0.22,
        caption="实景界面：内置真实《高等数学 a-2》原图/矫正卷帘灯箱，访客零登录即可核验",
        caption_size=8.1,
    )
    add_chip(slide, 6.46, 5.76, 1.92, 0.26, "34 科 / 4,649 考点",
             fill=AZURITE_WASH, line=AZURITE, text_color=AZURITE, size=7.4)
    add_chip(slide, 8.50, 5.76, 1.88, 0.26, "41,048 知识卡片",
             fill=TEAL_WASH, line=MALACHITE, text_color=MALACHITE, size=7.4)
    add_chip(slide, 10.50, 5.76, 2.04, 0.26, "3 层先修 / FSRS 闭环",
             fill=GOLD_WASH, line=GOLD, text_color=GOLD, size=7.4)

    # Bottom 11 self-built university courses strip with clickable-style chips
    add_card(slide, 0.62, 6.18, 12.09, 0.70, fill=AZURITE, line=None, radius=0.04,
             shadow=False, left_bar=GOLD, bar_w=0.06)
    add_textbox(slide, 0.84, 6.24, 2.00, 0.22,
                text="11 门自建原创大学核心课", size=8.6, color=GOLD_BRIGHT, bold=True)
    courses = ["高等数学", "线性代数", "概率统计", "离散数学", "计算机 408", "数据库",
               "软件工程", "C 语言", "大学物理", "数字电子", "模拟电子"]
    cx = 0.84
    for cname in courses:
        cw = len(cname) * 0.135 + 0.24
        add_chip(slide, cx, 6.50, cw, 0.25, cname, fill=AZURITE_MID, line=DARK_RULE,
                 text_color=IVORY, size=7.2, bold=False, radius=0.14)
        cx += cw + 0.10


def build_p12_innovation_mechanism(prs: Presentation):
    """P12: Core Innovation 2 — Mechanism & Solution innovation (fig2 + 3 bold mineral KPI blocks)."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_content_chrome(
        slide, 2,
        "机制创新与解决方案创新：知识硬约束与轻量协同",
        "围绕教育场景对可靠性、算力成本与小样本诊断的三重需求，构建三项可复现的核心工程机制。",
        12, sub_crumb="机制与方案创新",
    )

    add_fig_mat(
        slide, FIGS / "fig2_pipeline_guard.png", x=0.62, y=1.54, w=6.88, h=5.06,
        pad=0.12, top_accent=MALACHITE,
        caption="图 1  八态异步任务状态机与三层防幻觉引用双校验闭环", caption_size=8.3,
    )

    rx = 7.78
    rw = 4.93
    blocks = [
        ("4.55% → 0.00%", "三层防幻觉双校验（违规率归零）", MALACHITE, 1.00, "越界清零",
         "检索弱命中直接阻断硬答；强制 JSON 校验引用 ID 100% 落入候选集；同源 512 维向量计算余弦下限 cos(φ(q), φ(c)) ≥ τ，不达标重试 ≤1 次后主动拒答（9.09%）转人工复核。"),
        ("2C4G · LRU ≤ 3", "双档共享契约与单机轻量化", AZURITE, 0.85, "无 GPU 依赖",
         "快档（RapidOCR + 窄条补号 + HSV 红笔分离）与精档（逐题 VLM / MinerU）输出同一题目契约，下游零特判；34 学科四件套按需加载并最多常驻 3 片索引。"),
        ("ECE + FSRS", "可校准认知建模与反事实推演", GOLD, 0.78, "量化决策",
         "面向小样本冷启动采用贝叶斯先验平滑与指数滑动，同步输出期望校准误差 ECE 量化可信度；叠加有向先修图反事实推演与 FSRS 幂律曲线，形成量化复习优先级。"),
    ]
    sy = 1.54
    for i, (kpi, head, col, prog, ctxt, body) in enumerate(blocks):
        add_card(slide, rx, sy, rw, 1.62, fill=PAPER_CARD, line=RULE_INK, line_pt=0.6,
                 alpha_pct=92, radius=0.03, left_bar=col, bar_w=0.056, shadow=True, shadow_alpha=12)
        add_textbox(slide, rx + 0.18, sy + 0.11, 3.20, 0.40, text=kpi, size=22, color=col,
                    bold=True, font_name=FONT_MONO, line_spacing=1.05)
        add_chip(slide, rx + rw - 1.12, sy + 0.18, 0.94, 0.22, ctxt,
                 fill=TEAL_WASH if col == MALACHITE else (AZURITE_WASH if col == AZURITE else GOLD_WASH),
                 line=col, text_color=col, size=6.9, line_pt=0.45)
        add_textbox(slide, rx + 0.18, sy + 0.50, rw - 0.34, 0.24, text=head,
                    size=10.8, color=INK, bold=True)
        add_metric_bar(slide, rx + 0.18, sy + 0.78, rw - 0.36, 0.055, prog, fill=col)
        add_textbox(slide, rx + 0.18, sy + 0.90, rw - 0.34, 0.64, text=body,
                    size=8.8, color=BODY_INK, line_spacing=1.32)
        sy += 1.76


def build_p14_architecture(prs: Presentation):
    """P14: Tech & Eng 1 — 5-layer architecture, module complexity & 34-subject hybrid retrieval."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_content_chrome(
        slide, 3,
        "五层端云架构、模块复杂度与 34 学科混合检索",
        "以清晰跨语言解耦与可插拔学科索引支撑单机稳定运行，全部内部通信走双向签名与内网隔离。",
        14, sub_crumb="系统架构与复杂度",
    )

    add_fig_mat(
        slide, FIGS / "fig1_arch.png", x=0.62, y=1.54, w=7.02, h=5.06,
        pad=0.10, top_accent=AZURITE,
        caption="图 2  五层端云协同架构与跨进程安全边界（Compose 7 服务）", caption_size=8.3,
    )

    rx = 7.90
    rw = 4.81
    add_textbox(slide, rx, 1.50, rw, 0.22,
                text="核心业务代码规模与工程分层（不含测试）", size=9.0, color=MUTED_INK, bold=True)
    ckpis = [
        ("79,046", "行核心业务代码", AZURITE),
        ("315 / 19", "业务文件 / 接口类", MALACHITE),
        ("22 / 7", "数据表 / Compose 服务", GOLD),
    ]
    kw = (rw - 0.24) / 3.0
    for i, (val, lbl, col) in enumerate(ckpis):
        kx = rx + i * (kw + 0.12)
        add_card(slide, kx, 1.78, kw, 0.80, fill=PAPER_CARD, line=RULE_INK, line_pt=0.55,
                 alpha_pct=92, radius=0.04, top_bar=col, bar_w=0.036, shadow=False)
        add_textbox(slide, kx + 0.08, 1.90, kw - 0.16, 0.34, text=val, size=17.5, color=col,
                    bold=True, font_name=FONT_MONO, align=PP_ALIGN.CENTER)
        add_textbox(slide, kx + 0.06, 2.26, kw - 0.12, 0.24, text=lbl, size=7.6, color=BODY_INK,
                    align=PP_ALIGN.CENTER)

    # Compact 3-tier code breakdown table
    tbl_s = slide.shapes.add_table(4, 3, Inches(rx), Inches(2.74), Inches(rw), Inches(1.48))
    t = tbl_s.table
    for ci, w in enumerate([1.48, 1.80, 1.53]):
        t.columns[ci].width = Inches(w)
    tdata = [
        ["子系统", "主要技术栈", "文件 / 代码行"],
        ["前端工作台", "Vue 3 / TS / PWA", "127 / 58,842"],
        ["业务后端", "Spring Boot 3.2.5", "140 / 12,253"],
        ["AI 微服务", "FastAPI / Celery / FAISS", "48 / 7,951"],
    ]
    for r in range(4):
        t.rows[r].height = Inches(0.37)
        for c in range(3):
            cell = t.cell(r, c)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.margin_left = Inches(0.08)
            cell.margin_right = Inches(0.08)
            cell.fill.solid()
            cell.fill.fore_color.rgb = AZURITE if r == 0 else (PAPER_CARD if r % 2 == 1 else AZURITE_WASH)
            set_cell_border(cell, bottom=("D5CCBD", 0.6))
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.RIGHT if c == 2 else PP_ALIGN.LEFT
            run = p.add_run()
            run.text = tdata[r][c]
            set_run_font(run, 8.6 if r > 0 else 8.8, IVORY if r == 0 else (INK if c == 0 else BODY_INK),
                         bold=(r == 0 or c == 0),
                         font_name=FONT_MONO if (c == 2 and r > 0) else FONT_CN)

    # Bottom technical details card
    add_card(slide, rx, 4.40, rw, 2.20, fill=PAPER_CARD, line=RULE_INK, line_pt=0.6,
             alpha_pct=92, radius=0.03, left_bar=AZURITE_MID, bar_w=0.048, shadow=True, shadow_alpha=11)
    add_multi_paras(slide, rx + 0.18, 4.54, rw - 0.32, 1.94, [
        ("34 学科可插拔底座：", "全库 4,649 考点、41,048 张卡片、6,634 条先修边；11 门大学原创课占 418 考点 / 2,670 卡片，FAISS P50 为 0.75–15.24 ms。"),
        ("BM25 + 512 维 ONNX 融合：", "词项精确命中术语（含 408 同义词），ONNX 语义模型 bge-small-zh-v1.5 召回口语改写，LRU ≤ 3 管控单机内存。"),
        ("双因子与防重放签名：", "/login 接入图形码 + 短信 + BCrypt + JWT；Java 与 Python 内部通信全量携带时间戳、traceId 与 HMAC-SHA256 双向签名（缺签或超时返 401）。"),
    ], size=8.85, color=BODY_INK, lead_color=AZURITE, line_spacing=1.34, space_after=6)


def build_p15_benchmarks(prs: Presentation):
    """P15: Tech & Eng 2 — Stratified benchmarks with native progress bars & tuning closure."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_content_chrome(
        slide, 3,
        "分层性能实测、硬件口径与消融基准",
        "明确区分本地 CPU 与单机云主机配置，按预处理、视觉切分、检索消融、并发与端到端五层实测。",
        15, sub_crumb="性能与消融基准",
    )

    add_fig_mat(
        slide, FIGS / "fig3_benchmark.png", x=0.62, y=1.54, w=7.14, h=5.06,
        pad=0.08, top_accent=AZURITE_MID,
        caption="图 3  分层视觉与检索基准、11 门大学分片 P50 时延及三层校验消融对照", caption_size=8.1,
    )

    rx = 8.00
    rw = 4.71
    # Hardware badge banner
    add_card(slide, rx, 1.54, rw, 0.66, fill=AZURITE, line=None, radius=0.04,
             left_bar=GOLD, bar_w=0.055, shadow=False)
    add_textbox(slide, rx + 0.18, 1.62, rw - 0.30, 0.22,
                text="标定硬件口径（零 GPU 依赖）", size=9.2, color=GOLD_BRIGHT, bold=True)
    add_textbox(slide, rx + 0.18, 1.85, rw - 0.30, 0.26,
                text="本地 CPU 笔记本（Win 11 / 8 GB Lite） · 公网 2 核 4 GB HTTPS",
                size=8.1, color=IVORY_SUB)

    # 7-row benchmark list wrapped inside crisp translucent xuan card for 100% contrast!
    add_card(slide, rx, 2.28, rw, 3.38, fill=PAPER_CARD, line=RULE_INK, line_pt=0.6,
             alpha_pct=93, radius=0.03, left_bar=MALACHITE, bar_w=0.044, shadow=True, shadow_alpha=10)
    bench_rows = [
        ("透视脱敏预处理", "195.33 ms · 版面 100%", 1.00, MALACHITE),
        ("快档题号切分 F1", "1.000 · P50 3.81 / P95 6.13 s", 1.00, MALACHITE),
        ("快档字符召回", "99.19%（10 页 44 题）", 0.992, AZURITE),
        ("精档手写作答召回", "83.8%–84.9%（低置信标黄）", 0.844, GOLD_CHEV),
        ("跨科检索 Top-3", "97.73% · 越界引用 0.00%", 0.977, MALACHITE),
        ("同义改写 Recall@5", "78.89%（9 科 90 条 · 已补 408）", 0.789, GOLD_CHEV),
        ("20 并发读接口 / 真卷", "P95 18–41 ms (0败) · 真卷 ~47 s", 0.96, AZURITE_MID),
    ]
    ry = 2.40
    rh = 0.458
    for lbl, val, ratio, col in bench_rows:
        add_textbox(slide, rx + 0.16, ry, 1.72, 0.21, text=lbl, size=8.3, color=INK, bold=True)
        add_textbox(slide, rx + 1.88, ry, rw - 2.04, 0.21, text=val, size=7.5,
                    color=col, bold=True, font_name=FONT_MONO, align=PP_ALIGN.RIGHT, word_wrap=False)
        add_metric_bar(slide, rx + 0.16, ry + 0.23, rw - 0.32, 0.072, ratio, fill=col)
        ry += rh

    # Tuning & next-stage card
    add_card(slide, rx, 5.76, rw, 1.06, fill=PAPER_CARD, line=RULE_INK, line_pt=0.6,
             alpha_pct=92, radius=0.03, left_bar=CINNABAR, bar_w=0.048, shadow=False)
    add_textbox(slide, rx + 0.16, 5.84, rw - 0.28, 0.22,
                text="四项工程调优与下阶段迭代", size=8.9, color=CINNABAR, bold=True)
    add_textbox(slide, rx + 0.16, 6.08, rw - 0.28, 0.66,
                text="已落地：LRU≤3 限驻、上传前无损压缩、轮询增量刷新、梯度超时（后端 65/120 s、Nginx 155 s、前端 90/150 s）。下阶段：作答区独立切片提升手写召回、408 同义词独立集复测与写队列压测。",
                size=8.2, color=BODY_INK, line_spacing=1.32)


def build_p16_quality_compliance(prs: Presentation):
    """P16: Tech & Eng 3 — Top azurite KPI banner + traceable chevron chain + test bars + compliance."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_content_chrome(
        slide, 3,
        "研发过程可追溯、524 项测试与开源合规底线",
        "完整覆盖需求、架构、编码、审计、测试与文档生命周期，为复赛 AI 辅助代码评测提供清晰证据。",
        16, sub_crumb="质量、安全与合规",
    )

    # Top full-width deep azurite KPI banner
    by = 1.50
    bh = 1.24
    banner = add_card(slide, 0.62, by, 12.09, bh, fill=AZURITE, line=None,
                      alpha_pct=100, radius=0.024, top_bar=GOLD, bar_w=0.04,
                      shadow=True, shadow_alpha=22)
    bkpis = [
        ("524", " 项", "全栈自动化回归通过（97 文件）", IVORY),
        ("86.15%", "", "AI 服务 pytest 语句覆盖率", TEAL_BRIGHT),
        ("42", " s", "Worker 停启积压自愈时间", GOLD_BRIGHT),
        ("0", " 项", "GPL / AGPL 运行时传染依赖", IVORY),
    ]
    bw = 12.09 / 4.0
    for i, (num, unit, lbl, col) in enumerate(bkpis):
        bx = 0.62 + i * bw
        segs = [(num, 29, col, True, FONT_MONO)]
        if unit:
            segs.append((unit, 14, col, True, FONT_CN))
        add_rich_para(slide, bx + 0.14, by + 0.20, bw - 0.28, 0.54, segs,
                      align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.BOTTOM, word_wrap=False)
        add_textbox(slide, bx + 0.14, by + 0.80, bw - 0.28, 0.26,
                    text=lbl, size=8.8, color=IVORY_SUB, align=PP_ALIGN.CENTER)
        if i < 3:
            add_rule_v(slide, bx + bw, by + 0.26, bh - 0.52, DARK_RULE, thickness_in=0.011)

    # Bottom Left Column: 4-step traceable chevron chain + 3 test progress bars + bug closures
    lx, lw = 0.62, 5.88
    cy = 2.98
    add_textbox(slide, lx, cy, lw, 0.26,
                text="可追溯软件过程与五轮审计缺陷闭环", size=12.2, color=INK, bold=True)

    # Mini 4-step chevron chain
    chain = [("需求契约", AZURITE), ("架构/22表", AZURITE_MID), ("审计/闭环", MALACHITE), ("524 回归", GOLD)]
    ch_w = 1.44
    for i, (lbl, col) in enumerate(chain):
        add_chevron_node(slide, lx + i * 1.43, cy + 0.34, ch_w + (0.04 if i < 3 else 0), 0.34,
                         fill=col, is_first=(i == 0))
        add_textbox(slide, lx + i * 1.43 + (0.04 if i == 0 else 0.12), cy + 0.34, ch_w - 0.12, 0.34,
                    text=lbl, size=8.0, color=IVORY, bold=True, align=PP_ALIGN.CENTER,
                    valign=MSO_ANCHOR.MIDDLE, word_wrap=False)

    # 3 Test Suites with native progress bars
    tbars = [
        ("AI 服务 pytest", "281 / 281  ·  覆盖率 86.15%", 1.00, MALACHITE),
        ("Java 后端 JUnit", "172 通过 · 1 跳过 · 0 失败", 0.994, AZURITE),
        ("Vue 前端 Vitest", "71 / 71  ·  18 测试文件全绿", 1.00, GOLD),
    ]
    ty = cy + 0.86
    for name, res, rat, col in tbars:
        add_textbox(slide, lx, ty, 1.85, 0.20, text=name, size=8.6, color=INK, bold=True)
        add_textbox(slide, lx + 1.85, ty, lw - 1.85, 0.20, text=res, size=8.0,
                    color=col, bold=True, font_name=FONT_MONO, align=PP_ALIGN.RIGHT, word_wrap=False)
        add_metric_bar(slide, lx, ty + 0.23, lw, 0.068, rat, fill=col)
        ty += 0.42

    add_card(slide, lx, cy + 2.18, lw, 1.66, fill=PAPER_CARD, line=RULE_INK, line_pt=0.6,
             alpha_pct=92, radius=0.03, left_bar=AZURITE, bar_w=0.048, shadow=False)
    add_multi_paras(slide, lx + 0.16, cy + 2.30, lw - 0.30, 1.46, [
        ("Playwright 双端实测：", "1440px / 390px 遍历 10 个核心路由 0 控制台报错、0 页面报错、0 溢出。"),
        ("缺陷闭环 ① 状态一致：", "重归因按轮次加行锁并事务替换派生表，消除旧变体残留；清理 H2 并发冲突。"),
        ("缺陷闭环 ② 渲染与中文校验：", "修复裸上下标正则、补齐 PWA 图标与中文 DTO 提示；演示态直连真实短信与验证码接口。"),
    ], size=8.6, color=BODY_INK, lead_color=INK, line_spacing=1.34, space_after=5)

    # Bottom Right Column: Security, Privacy & Open-Source / Corpus Compliance
    rx, rw = 6.82, 5.89
    add_textbox(slide, rx, cy, rw, 0.26,
                text="安全可靠性、数据治理与开源合规", size=12.2, color=INK, bold=True)
    sec_cards = [
        ("多租户隔离", "16 张用户表 SQL 层按 user_id 隔离，跨用户访问统一返 404；防路径穿越与 HMAC 双向防重放。", AZURITE),
        ("文件治理与容灾", "上传文件 SHA-256 去重，默认保留 30 天定时清理；Worker 停启积压队列不丢任务、42 s 自愈。", MALACHITE),
        ("开源依赖协议", "核心运行时均为 Apache-2.0（RapidOCR / PDFBox / ZXing / pypdfium2）、MIT 与 LGPL-2.1。", GOLD),
        ("语料授权边界", "11 门大学核心课与全部源码原创自建；23 门 K-12 扩展严格标注 CC BY-NC 4.0 非商用演示。", CINNABAR),
    ]
    sy = cy + 0.36
    for i, (head, desc, col) in enumerate(sec_cards):
        add_card(slide, rx, sy, rw, 0.72, fill=PAPER_CARD, line=RULE_INK, line_pt=0.55,
                 alpha_pct=92, radius=0.03, left_bar=col, bar_w=0.045, shadow=False)
        add_chip(slide, rx + 0.14, sy + 0.21, 1.18, 0.28, head,
                 fill=AZURITE_WASH if col == AZURITE else (TEAL_WASH if col == MALACHITE else (GOLD_WASH if col == GOLD else CINN_WASH)),
                 line=col, text_color=col, size=7.4, line_pt=0.45)
        add_textbox(slide, rx + 1.44, sy + 0.08, rw - 1.58, 0.56, text=desc,
                    size=8.6, color=BODY_INK, line_spacing=1.30, valign=MSO_ANCHOR.MIDDLE)
        sy += 0.84

    add_rect(slide, rx, cy + 3.70, rw, 0.36, fill=TEAL_WASH, line=MALACHITE, line_pt=0.6, radius=0.08)
    add_textbox(slide, rx + 0.14, cy + 3.70, rw - 0.28, 0.36,
                text="Apache-2.0 · MIT · LGPL-2.1（零 GPL/AGPL） | 商用前将逐项核验或替换 K-12 扩展语料",
                size=7.9, color=MALACHITE, bold=True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)


def build_p18_application_value(prs: Presentation):
    """P18: Application Value 1 — 3 translucent xuan editorial columns + azurite retention chevron flywheel."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_content_chrome(
        slide, 4,
        "商业前景、社会效益与可持续留存机制",
        "锚定高校理工科高频纸质复盘刚需，兼具低边际成本可持续性、普惠教育价值与长期使用粘性。",
        18, sub_crumb="商业与社会效益",
    )

    cols = [
        ("01", "高频刚需与目标市场", AZURITE, "理工科 + 考研",
         "面向全国高校理工科与计算机专业在校大学生，聚焦期中随堂卷、期末冲刺与考研 408 刷卷等强先修、高公式密度复盘场景。",
         [
             ("覆盖面广：", "高数、线代、概率论、离散、大物、模电/数电、C 语言、数据库、软工与 408 均属主干必修课。"),
             ("痛点高频：", "每学期多轮作业测验高频产生纸质卷与笔记，整理需求贯穿本科全程。"),
         ]),
        ("02", "普惠社会效益", MALACHITE, "负责任 AI",
         "将教材级可核对错因诊断与先修溯源带给普通高校学生，缩小优质辅导资源差距。",
         [
             ("启发式育人：", "防剧透苏格拉底引导思考、引用原文一键可核，辅助独立理解而非代答抄写。"),
             ("低门槛复用：", "单台 2 核 4 GB CPU 主机即可运行整套服务，便于社团与课程组低成本部署。"),
         ]),
        ("03", "可持续商业与成本结构", GOLD, "边际成本可控",
         "依托快/精双档路由控制模型调用成本，形成从个人工具到校本教研的清晰延展路径。",
         [
             ("成本可控：", "日常印刷卷快档纯本地执行、零模型边际费用；精档按需调用并设配额降级。"),
             ("延展模式：", "个人基础端免费获客 → 生态分发与精档增值 → 教研室校本私有化部署。"),
         ]),
    ]

    cw = 3.84
    cgap = 0.285
    cy = 1.56
    for i, (num, head, col, chip_txt, lead, bullets) in enumerate(cols):
        cx = 0.62 + i * (cw + cgap)
        add_card(slide, cx, cy, cw, 3.82, fill=PAPER_CARD, line=RULE_INK, line_pt=0.65,
                 alpha_pct=92, radius=0.03, top_bar=col, bar_w=0.048, shadow=True, shadow_alpha=12)
        add_textbox(slide, cx + 0.22, cy + 0.18, 0.90, 0.46, text=num, size=28, color=col,
                    bold=True, font_name=FONT_MONO, line_spacing=1.0)
        add_chip(slide, cx + cw - 1.24, cy + 0.26, 1.02, 0.24, chip_txt,
                 fill=AZURITE_WASH if col == AZURITE else (TEAL_WASH if col == MALACHITE else GOLD_WASH),
                 line=col, text_color=col, size=7.2, line_pt=0.45)
        add_textbox(slide, cx + 0.22, cy + 0.72, cw - 0.44, 0.34, text=head,
                    size=13.5, color=INK, bold=True)
        add_textbox(slide, cx + 0.22, cy + 1.12, cw - 0.44, 0.92, text=lead,
                    size=9.5, color=BODY_INK, line_spacing=1.40)
        add_rule_h(slide, cx + 0.22, cy + 2.12, cw - 0.44, RULE_SOFT, thickness_in=0.010)
        add_multi_paras(slide, cx + 0.22, cy + 2.26, cw - 0.44, 1.40, bullets,
                        size=9.0, color=BODY_INK, lead_color=INK, line_spacing=1.35, space_after=6)

    # Bottom deep-azurite retention flywheel chevron bar
    fy = 5.58
    fh = 1.26
    add_card(slide, 0.62, fy, 12.09, fh, fill=AZURITE, line=None,
             alpha_pct=100, radius=0.024, top_bar=GOLD, bar_w=0.036, shadow=True, shadow_alpha=20)
    add_textbox(slide, 0.88, fy + 0.14, 11.4, 0.22,
                text="持续留存飞轮  ·  为什么不是“考完一次就卸载”",
                size=9.0, color=GOLD_BRIGHT, bold=True, char_spacing=20)

    nodes = [
        ("01 拍卷建档", "积累个人真题与手写笔记", AZURITE_MID),
        ("02 FSRS 回访", "遗忘临界点自动触发复习", MALACHITE),
        ("03 星图沉淀", "跨卷追踪薄弱先修演化", GOLD_CHEV),
        ("04 零锁定迁移", "PDF / Obsidian / Anki 带走", CINNABAR),
    ]
    nw = 2.86
    for i, (nh, nd, col) in enumerate(nodes):
        nx = 0.86 + i * 2.91
        add_chevron_node(slide, nx, fy + 0.44, nw + (0.04 if i < 3 else 0), 0.66,
                         fill=col, is_first=(i == 0))
        lpad = 0.18 if i == 0 else 0.34
        add_textbox(slide, nx + lpad, fy + 0.50, nw - lpad - 0.24, 0.26,
                    text=nh, size=10.6, color=IVORY, bold=True)
        add_textbox(slide, nx + lpad, fy + 0.77, nw - lpad - 0.24, 0.22,
                    text=nd, size=8.0, color=IVORY_SUB)


def build_p19_roadmap_rollout(prs: Presentation):
    """P19: Application Value 2 — Roadmap Gantt + M1–M6 chips + 3-step rollout chevron ladder."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_content_chrome(
        slide, 4,
        "全赛程路线图、三步推广路径与验证规划",
        "明确区分已完成基线与复赛/决赛拟执行计划，沿个人试用、移动分发与校本教研三层稳步落地。",
        19, sub_crumb="路线图与推广路径",
    )

    add_fig_mat(
        slide, FIGS / "fig5_roadmap.png", x=0.62, y=1.52, w=7.92, h=3.26,
        pad=0.07, top_accent=CINNABAR,
        caption="图 4  第二十届软件创新大赛六阶段里程碑甘特图（实心=达成/进行中，斜纹/点纹=拟执行）",
        caption_size=7.9,
    )

    rx, rw = 8.76, 3.95
    add_card(slide, rx, 1.52, rw, 3.01, fill=PAPER_CARD, line=RULE_INK, line_pt=0.65,
             alpha_pct=92, radius=0.03, top_bar=AZURITE, bar_w=0.04, shadow=True, shadow_alpha=12)
    add_textbox(slide, rx + 0.18, 1.66, rw - 0.36, 0.26,
                text="官方节点与当前进度核对", size=11.4, color=INK, bold=True)
    mstones = [
        ("已完成", "M1–M2", MALACHITE, TEAL_WASH,
         "34 学科索引、三端 PWA、Capacitor Android 工程壳、524 项回归与 2 核 4 GB 公网 HTTPS 部署。"),
        ("进行中", "M3 · 01.15", AZURITE, AZURITE_WASH,
         "完成初赛计划书五道闸复核及 6 份官方模板文档匿名定稿。"),
        ("拟执行", "M4–M6", GOLD, GOLD_WASH,
         "补齐复杂手写样本、Android APK 真机验收、独立对照试用与复赛/决赛冲刺。"),
    ]
    my = 2.02
    for status, code, col, wash, desc in mstones:
        add_chip(slide, rx + 0.18, my, 0.66, 0.22, status, fill=wash, line=col,
                 text_color=col, size=6.9, line_pt=0.45)
        add_textbox(slide, rx + 0.92, my - 0.01, 2.0, 0.24, text=code, size=8.8,
                    color=col, bold=True, font_name=FONT_MONO, valign=MSO_ANCHOR.MIDDLE)
        add_textbox(slide, rx + 0.18, my + 0.25, rw - 0.36, 0.52, text=desc,
                    size=8.3, color=BODY_INK, line_spacing=1.28)
        my += 0.83

    # Bottom: 3-step rollout CHEVRON ladder
    ly = 4.98
    add_textbox(slide, 0.62, ly - 0.22, 6.0, 0.20,
                text="三步推广落地路径", size=9.2, color=AZURITE, bold=True)
    ladder = [
        ("STEP 01", "校内零门槛免费试用", AZURITE,
         "依托公网 HTTPS/PWA 与离线体验模式，面向理工科本科生开放试用，围绕高数/408/模电收集真卷，量化耗时与校对频次。"),
        ("STEP 02", "Android 真机与开放平台分发", MALACHITE,
         "基于已落库的 Capacitor Android 工程壳，复赛阶段推进真机 APK 打包与 OPPO 开放平台对接，探索跨端传卷并收集反馈。"),
        ("STEP 03", "校本教研私有化与分片共建", CINNABAR,
         "开放标准 JSON 四件套学科格式，支持任课教师与教研室低成本导入校本大纲与习题卡片，形成私有化课程复盘工具。"),
    ]
    lw = 4.04
    for i, (tag, head, col, desc) in enumerate(ladder):
        lx = 0.62 + i * 4.02
        add_chevron_node(slide, lx, ly, lw + (0.06 if i < 2 else 0), 1.44,
                         fill=col, is_first=(i == 0))
        lpad = 0.22 if i == 0 else 0.42
        add_textbox(slide, lx + lpad, ly + 0.14, lw - lpad - 0.34, 0.20,
                    text=tag, size=8.1, color=GOLD_BRIGHT, bold=True, font_name=FONT_MONO)
        add_textbox(slide, lx + lpad, ly + 0.35, lw - lpad - 0.34, 0.28,
                    text=head, size=11.4, color=IVORY, bold=True)
        add_textbox(slide, lx + lpad, ly + 0.68, lw - lpad - 0.34, 0.66,
                    text=desc, size=8.5, color=IVORY_SUB, line_spacing=1.30)

    add_card(slide, 0.62, 6.56, 12.09, 0.36, fill=GOLD_WASH, line=GOLD, line_pt=0.55,
             radius=0.14, shadow=False)
    add_textbox(slide, 0.78, 6.56, 11.77, 0.36,
                text="下一阶段验证计划：真实多机型 Android 真机采集、独立学生对照试用数据、短信实码及 Anki 客户端实际导入验证将在 M4–M5 阶段推进并归档实测记录。",
                size=8.4, color=AZURITE, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)


def build_p20_closing(prs: Presentation):
    """Approved Qinglv gold-leaf closing."""
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    add_fullbleed_bg(slide, ASSETS / "bg_qinglv_closing.jpg")

    add_rect(slide, 0, 0, W_IN, 0.055, fill=AZURITE)
    add_rect(slide, 0, 0.055, W_IN, 0.018, fill=GOLD)
    add_oriental_corners(slide, margin_x=0.46, margin_y=0.36, length=0.28, col_tl=GOLD, col_br=AZURITE)

    add_rule_h(slide, 3.60, 1.56, 2.10, GOLD, thickness_in=0.012)
    add_textbox(slide, 5.75, 1.42, 1.83, 0.28,
                text="THANK YOU", size=10.5, color=CINNABAR, bold=True,
                font_name=FONT_MONO, char_spacing=200, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
    add_rule_h(slide, 7.63, 1.56, 2.10, GOLD, thickness_in=0.012)

    add_textbox(slide, 0.80, 1.94, 11.733, 0.98,
                text="知阅启思", size=56, color=INK, bold=True,
                align=PP_ALIGN.CENTER, line_spacing=1.08, char_spacing=110)
    add_cinnabar_seal(slide, 8.36, 2.08, size=0.36, char="思")

    add_textbox(slide, 1.10, 3.04, 11.133, 0.44,
                text="让每一份纸质试卷与手写笔记，沉淀为可核查、可溯源、可带走的个人认知档案",
                size=13.5, color=BODY_INK, align=PP_ALIGN.CENTER, line_spacing=1.30)

    add_rule_h(slide, 5.20, 3.64, 1.40, GOLD, thickness_in=0.022)
    add_rule_h(slide, 6.72, 3.64, 1.40, MALACHITE, thickness_in=0.022)

    kpis = [
        ("34", " 学科", "含 11 门自建大学核心课", AZURITE),
        ("41,048", "", "可回查原子知识卡片", MALACHITE),
        ("0.00%", "", "三层防幻觉越界引用率", GOLD),
        ("524", " 项", "三端全栈自动化通过", CINNABAR),
    ]
    kw = 2.52
    kgap = 0.28
    start_x = (W_IN - (4 * kw + 3 * kgap)) / 2
    ky = 3.98
    for i, (num, unit, desc, col) in enumerate(kpis):
        cx = start_x + i * (kw + kgap)
        add_rect(slide, cx, ky, kw, 1.40, fill=PAPER, line=RULE_INK, line_pt=0.65, alpha_pct=88)
        add_rect(slide, cx, ky, kw, 0.045, fill=col)
        segs = [(num, 33, col, True, FONT_MONO)]
        if unit:
            segs.append((unit, 15, col, True, FONT_CN))
        add_rich_para(slide, cx + 0.08, ky + 0.24, kw - 0.16, 0.62, segs,
                      align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.BOTTOM, word_wrap=False)
        add_textbox(slide, cx + 0.08, ky + 0.94, kw - 0.16, 0.30,
                    text=desc, size=9.8, color=BODY_INK, align=PP_ALIGN.CENTER)

    band_y = 6.74
    add_rect(slide, 0, band_y, W_IN, H_IN - band_y, fill=AZURITE)
    add_rect(slide, 0, band_y, W_IN, 0.022, fill=GOLD)
    add_textbox(slide, 0.72, band_y + 0.18, 5.60, 0.36,
                text="敬请各位评委老师批评指正",
                size=13, color=IVORY, valign=MSO_ANCHOR.MIDDLE)
    add_textbox(slide, 6.60, band_y + 0.20, 6.00, 0.34,
                text="第二十届全国大学生软件创新大赛 · 赛题一（匿名答辩版）",
                size=9.5, color=GOLD_BRIGHT, align=PP_ALIGN.RIGHT, valign=MSO_ANCHOR.MIDDLE)


def set_speaker_notes(slide, text: str):
    notes_slide = slide.notes_slide
    tf = notes_slide.notes_text_frame
    tf.text = text.strip()


SPEAKER_NOTES: list[str] = [
    # P01 [18s]
    "[00:00–00:18 | 18s] 各位评委老师好！今天汇报的作品是《知阅启思》——面向移动终端的多模态课程文档智能研学平台。我们聚焦第二十届全国大学生软件创新大赛赛题一“AI 赋能学习生产力”，把手机拍卷脱敏、防幻觉双校验归因与 FSRS 间隔复习接成一条连续闭环，让纸质试卷沉淀为可核查、可带走的个人认知档案。目前底座覆盖 34 个学科、11 门自建大学核心课，三层校验越界引用率为 0.00%，524 项全栈自动化测试全部通过。",
    # P02 [12s]
    "[00:18–00:30 | 12s] 汇报共 20 页，按“项目背景、核心功能、核心创新、技术工程、应用价值”五个章节依次展开。先从学生真实痛点和已落地的完整功能出发，再提炼创新点、展示工程实测证据，最后阐述商业与社会价值。",
    # P03 [6s]
    "[00:30–00:36 | 6s] 第一章，项目背景：高校理工科纸质试卷信息密度极高，为什么学生拍完照之后，考前复盘依然低效割裂？",
    # P04 [24s]
    "[00:36–01:00 | 24s] 我们总结了四个真实断层：第一，双栏公式和红笔批改混印一页，普通扫描软件导出纯文本会揉乱结构；第二，通用对话模型单次孤立、不留原卷坐标，遇到冷门专业课还容易跨纲编造依据；第三，常规错题本依赖手工标签，难辨当前疏漏还是上游先修欠账；第四，资料分散在相册、笔记、聊天和 Anki 四个工具里。知阅启思正是围绕赛题一要求，让 AI 走出一次性对话框，把知情权、选择权和控制权留在学生手里。",
    # P05 [6s]
    "[01:00–01:06 | 6s] 下面进入第二章核心功能，先从移动优先入口出发，完整走一遍拍卷、归因、诊断到导出的真实界面。",
    # P06 [28s]
    "[01:06–01:34 | 28s] 面向随身拍卷场景，同一套 Vue 3 应用按视口自适应三端：手机端 390px 配底部 5 槽导航与中央拍卷快门，并已落库 Capacitor Android 工程壳（含深色状态栏、触觉反馈与双击返回桥接）；平板端内置演算草稿板；桌面端展开双栏看片台。上传支持 JPG、PNG 与 PDF 页范围选裁、SHA-256 去重与无损压缩，服务端剥离 EXIF 定位信息，OpenCV 透视矫正与光照归一均值仅 195.33 毫秒，并对标准版式页眉姓名/密封线做物理遮蔽，默认保留 30 天定时清理。快档走本地 RapidOCR 秒级解析，精档对复杂手写调用逐题 VLM 与可选 MinerU 2.7.6，八态队列全程透明可观测。",
    # P07 [28s]
    "[01:34–02:02 | 28s] 试卷归因台是核心工作台。左侧原卷支持弹性卷帘与 BBox 题框锚定，点错因就能高亮对应位置；右侧每条论断都绑定学科知识卡片角标，点击即可展开原文抽屉核对。识别低置信区域会显式标黄，进入双候选 LaTeX 实时预览校对并保留原始留档；改完题干或判分后触发免 OCR 重新归因，事务级按轮次加行锁替换派生表。下方还配套三档递进变式（0.80 / 1.00 / 1.20）由服务端客观批改回写，原卷无可靠标答时标为待人工复核，并提供多轮防剧透苏格拉底启发导师。",
    # P08 [26s]
    "[02:02–02:28 | 26s] 学情诊断看板聚合综合掌握度、三维星图、章节柱图、错因环图与 90 天活跃热力图，并同步呈现在 390px 移动随身看板上。每一次判分、校对与变式作答都会通过三步闭环实时更新：先事务写回学习证据，再用贝叶斯先验平滑加指数滑动计算掌握度与期望校准误差 ECE，最后沿有向先修图执行 3 层 BFS 溯源与反事实沙盘推演，并按高杠杆公式排序最该优先攻克的根节点。结合 /history 历史台账与指纹缓存，多卷横向成长对比毫秒级呈现。",
    # P09 [26s]
    "[02:28–02:54 | 26s] 左侧四宫格完整展示长期沉淀与个人成长四张核心界面：双链知识库支持 34 学科检索与手写笔记拍图生成 Wikilink 汇入 3D 星图；AI 学科对话提供快速点拨、启发引导、深度拆解三档滑杆、语音输入、自动学科路由与卡片编号；个人认知画像呈现五维认知雷达与 7 日攻坚打卡；FSRS 今日复习依据幂律遗忘曲线与 14 日留存预测动态排程。右侧深青蓝零锁定导出中心打通 Obsidian 双向同步、PDFBox 加 ZXing 二维码回链 A4 错题卷及标准 Anki .apkg 卡包，资产 100% 归属学生。",
    # P10 [6s]
    "[02:54–03:00 | 6s] 基于刚才看到的完整实景闭环，第三章从范式、体验和底层机制三个层面提炼核心创新。",
    # P11 [22s]
    "[03:00–03:22 | 22s] 创新不止于底层技术。第一是范式创新，打破搜题和聊天碎片模式，构建“任务—页图—题目—考点—卡片—复习”可回查认知档案，首批聚焦高数、线代、概率论、离散、408、数据库、软工、C 语言、大物、数电、模电 11 门自建原创大学核心课；第二是入口创新，首屏光学暗室免登录即可拖动真实《高等数学 a-2》卷帘核对公式与先修链；第三是人机共治体验，低置信标黄、双候选校对、三档防剧透滑杆让控制权始终留在学生手里。",
    # P12 [26s]
    "[03:22–03:48 | 26s] 机制创新聚焦三项硬核工程设计。第一是三层防幻觉引用双校验：检索弱命中直接阻断硬答，生成后校验引用 ID 100% 落入本次候选集，并用同源 512 维向量计算余弦下限，不达标受控重试最多一次后主动拒答（9.09%）转人工复核，44 条可控实验中越界引用率由 4.55% 降至 0.00%。第二是双档共享契约与轻量化，34 学科四件套按需加载并 LRU 最多常驻 3 片，无 GPU 单机即可稳定运行。第三是可校准认知建模，把小样本冷启动的掌握度估计、ECE 校准与反事实先修推演接成量化决策链。",
    # P13 [6s]
    "[03:48–03:54 | 6s] 第四章技术工程，用架构复杂度、分层实测基准与全生命周期质量证据接受专家与 AI 代码评测检验。",
    # P14 [26s]
    "[03:54–04:20 | 26s] 系统采用“端侧 PWA/Capacitor + Spring Boot 3.2.5 业务中枢 + Redis/Celery 双队列 + FastAPI Python AI 引擎 + 内网持久化与索引底座”五层架构，Docker Compose 共 7 个服务。不含测试的核心业务代码共 315 个文件、79,046 行（前端 127 文件 58,842 行、后端 140 文件 12,253 行含 19 个 Controller、AI 服务 48 文件 7,951 行），22 张业务表边界清晰。34 学科共 4,649 个知识点、41,048 张原子卡片、6,634 条先修边，11 门大学原创课 FAISS P50 时延仅 0.75 至 15.24 毫秒；登录接入图形码、短信、BCrypt 与 JWT，Java 与 Python 通信全量走时间戳、traceId 与 HMAC-SHA256 双向防重放签名。",
    # P15 [26s]
    "[04:20–04:46 | 26s] 性能测试明确区分两套无 GPU 硬件：普通 CPU 笔记本与公网 2 核 4 GB 单机。12 页透视预处理均值 195.33 毫秒、单双栏判定 100%；10 页 44 题合成卷快档题号切分 F1 达 1.000、字符召回 99.19%、单页耗时 P50 3.81 秒、P95 6.13 秒；44 条文本 Top-3 召回 97.73%；9 科 90 条同义改写 Recall@5 为 78.89%，408 已补专业同义词表待独立集复测；4 个读接口 20 并发 0 失败、P95 18 至 41 毫秒；2 核 4 GB 公网真手写全链路约 47 秒。工程上落地了 LRU≤3 限驻、上传前无损压缩、轮询增量刷新，以及对齐 Nginx 155 秒与前端 150 秒的梯度超时阈值。",
    # P16 [24s]
    "[04:46–05:10 | 24s] 工程质量方面，截至 2026 年 12 月 27 日，全栈 524 项自动化回归全部通过（AI pytest 281 项且语句覆盖率 86.15%，Java 后端 173 项中 172 通过、1 项外部短信探针跳过、0 失败，Vue Vitest 18 文件 71 项通过），Playwright 双端 10 个核心路由 0 报错 0 溢出。16 张用户表在 SQL 层按 user_id 隔离，跨用户统一返 404；上传文件默认 30 天定时清理；Worker 停启 42 秒自愈。核心运行时依赖全部为 Apache-2.0、MIT 与 LGPL-2.1，零 GPL/AGPL 传染风险；11 门大学课全部自建原创，23 门 K-12 扩展按 CC BY-NC 4.0 严格标注非商用。",
    # P17 [6s]
    "[05:10–05:16 | 6s] 第五章应用价值，回答谁会用、为什么持续用、以及下一步怎么稳步落地。",
    # P18 [20s]
    "[05:16–05:36 | 20s] 本项目锚定全国高校理工科与计算机本科生期中期末及考研 408 的高频纸质复盘刚需。社会效益上，把教材级可核对归因和防剧透启发带给普通高校学生，且 2 核 4 GB 单机即可复用；商业模式上，日常快档纯本地运行零模型边际费用，精档设配额限流，沿“个人基础端免费获客 → 生态分发与精档增值 → 教研室校本私有化”递进。FSRS 遗忘曲线定期唤回、3D 知识星图持续沉淀与零锁定资产迁移共同构成长期留存飞轮。",
    # P19 [16s]
    "[05:36–05:52 | 16s] 路线图上，M1 与 M2 已完成，M3 初赛提交处于冲刺定稿阶段，M4 至 M6 为复赛与决赛拟执行计划。推广按三步走：先校内零门槛免费试用收集真卷样本，再基于已落库的 Capacitor Android 工程壳推进真机 APK 打包与 OPPO 开放平台对接，最后开放标准 JSON 四件套支持高校教研私有化共建。下一阶段我们将补齐多机型真机采集、独立学生对照试用、真实短信收码与 Anki 客户端实际导入验证。",
    # P20 [8s]
    "[05:52–06:00 | 8s] 知阅启思——让每一份纸质试卷与手写笔记，沉淀为可核查、可溯源、可带走的个人认知档案。34 个学科、41,048 张可回查知识卡片、0.00% 越界引用率、524 项自动化测试通过。汇报完毕，敬请各位评委老师批评指正！",
]


def main():
    prs = Presentation()
    prs.slide_width = Inches(W_IN)
    prs.slide_height = Inches(H_IN)
    prs.core_properties.author = ""
    prs.core_properties.last_modified_by = ""
    prs.core_properties.title = "知阅启思——多模态课程文档智能研学平台（参赛答辩汇报）"
    prs.core_properties.subject = "第二十届全国大学生软件创新大赛 · 赛题一"
    prs.core_properties.comments = ""

    build_p01_cover(prs)                                                        # 01
    build_p02_directory(prs)                                                    # 02
    build_divider(prs, 0, "项目背景",
                  "高校理工科纸质试卷信息密度极高，\n拍完照之后，为什么考前复盘依然低效割裂？",
                  3, "bg_qinglv_cover.jpg", "BACKGROUND")                       # 03
    build_p04_background(prs)                                                   # 04
    build_divider(prs, 1, "核心功能",
                  "围绕移动优先与多端协同，完整展示从拍卷脱敏、\n归因校对、诊断溯源到零锁定导出的闭环体验。",
                  5, "bg_qinglv_d02.jpg", "CORE FEATURES")                      # 05
    build_p06_upload_mobile(prs)                                                # 06
    build_p07_attribution_bench(prs)                                            # 07
    build_p08_dashboard_loop(prs)                                               # 08
    build_p09_knowledge_export(prs)                                             # 09
    build_divider(prs, 2, "核心创新",
                  "基于上述真实运行闭环，从题材范式、交互体验与\n底层防幻觉及轻量协同机制提炼差异化突破。",
                  10, "bg_qinglv_d03.jpg", "INNOVATION")                        # 10
    build_p11_innovation_paradigm(prs)                                          # 11
    build_p12_innovation_mechanism(prs)                                         # 12
    build_divider(prs, 3, "技术工程",
                  "以五层端云架构、分层实测基准与全周期工程证据，\n验证系统的技术深度、性能边界与代码质量。",
                  13, "bg_qinglv_d04.jpg", "ENGINEERING")                       # 13
    build_p14_architecture(prs)                                                 # 14
    build_p15_benchmarks(prs)                                                   # 15
    build_p16_quality_compliance(prs)                                           # 16
    build_divider(prs, 4, "应用价值",
                  "锚定高频刚需与普惠教育价值，清晰规划从校内试用、\n开放平台分发到校本教研的三步落地路径。",
                  17, "bg_qinglv_d05.jpg", "VALUE & ROADMAP")                   # 17
    build_p18_application_value(prs)                                            # 18
    build_p19_roadmap_rollout(prs)                                              # 19
    build_p20_closing(prs)                                                      # 20

    assert len(prs.slides) == len(SPEAKER_NOTES), "Speaker notes count must match slide count"
    for slide, note in zip(prs.slides, SPEAKER_NOTES):
        set_speaker_notes(slide, note)

    prs.save(str(OUT_PPTX))
    total_chars = sum(len(n) for n in SPEAKER_NOTES)
    print(f"Saved {OUT_PPTX} ({len(prs.slides)} slides, {total_chars} chars speaker notes)")


if __name__ == "__main__":
    main()
