"""为 demo 账号的 4 个种子任务生成与题干一致的原卷页图（raw + processed）。

生成到后端实际读取的 data/uploads/demo 下，并让题目 bbox 与图片排版一一对齐。
"""
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageEnhance

OUT_DIR = str(Path(__file__).resolve().parents[1] / "backend" / "data" / "demo" / "uploads" / "demo")
FONT_R = r"C:\Windows\Fonts\msyh.ttc"
FONT_B = r"C:\Windows\Fonts\msyhbd.ttc"
W, H = 1000, 1400

# bbox 统一排版：题目 1/2/3 分别落在 y=200/360/520 起，高 90
ITEM_TOPS = [200, 360, 520]
ITEM_H = 90

PAPERS = [
    {
        "name": "paper-1",
        "title": "2026 学年第一学期  高三数学随堂检测",
        "subject": "数学",
        "items": [
            ("1.", ["已知函数 f(x)=x²，求 f(2)。"]),
            ("2.", ["求函数 f(x)=x²-4x+3 的单调递减区间。"]),
            ("3.", ["解方程 2^(x-1)=8。"]),
        ],
    },
    {
        "name": "paper-2",
        "title": "2026 学年第一学期  高三数学单元检测（B 卷）",
        "subject": "数学",
        "items": [
            ("1.", ["已知等差数列 {a_n} 中 a_1=1，公差 d=2，求 a_5。"]),
            ("2.", ["求 sin30° 的值。"]),
            ("3.", ["求函数 y=x³-3x 的极值点。"]),
        ],
    },
    {
        "name": "physics",
        "title": "2026 学年第一学期  高三物理随堂检测",
        "subject": "物理",
        "items": [
            ("1.", ["质量为 2 kg 的物体在水平恒力 6 N 作用下运动，", "求物体加速度的大小与方向。"]),
            ("2.", ["闭合回路磁通量均匀增加时，", "感应电动势的方向如何判断？"]),
            ("3.", ["细绳系小球在水平面内做匀速圆周运动，", "向心加速度的方向如何？"]),
        ],
    },
    {
        "name": "cs408",
        "title": "2026 学年第一学期  计算机 408 随堂检测",
        "subject": "计算机学科专业基础",
        "items": [
            ("1.", ["虚拟内存页表项中的有效位与访问位", "分别起什么作用？"]),
            ("2.", ["堆的插入与删除堆顶操作的时间复杂度", "分别是多少？"]),
            ("3.", ["TCP 如何通过序号、确认与重传", "实现可靠传输？"]),
        ],
    },
]


def font(size, bold=False):
    return ImageFont.truetype(FONT_B if bold else FONT_R, size)


def draw_header(d: ImageDraw.ImageDraw, subject: str, title: str):
    f_small = font(19)
    f_title = font(30, bold=True)
    d.text((80, 44), "姓名：示例同学      学号：20250318      班级：课程示例班", font=f_small, fill="#333333")
    d.text((700, 44), f"科目：{subject}", font=f_small, fill="#333333")
    d.line([(80, 84), (920, 84)], fill="#888888", width=1)
    tw = d.textlength(title, font=f_title)
    d.text(((W - tw) / 2, 104), title, font=f_title, fill="#111111")
    d.line([(80, 158), (920, 158)], fill="#BBBBBB", width=1)


def draw_seal_line(d: ImageDraw.ImageDraw):
    f = font(14)
    text = "密  封  线  内  不  要  答  题"
    x = W - 44
    y = 240
    for ch in text:
        d.text((x, y), ch, font=f, fill="#AAAAAA")
        y += 20


def make_page(paper: dict) -> Image.Image:
    img = Image.new("RGB", (W, H), "#FFFFFF")
    d = ImageDraw.Draw(img)
    d.rectangle([(10, 10), (W - 11, H - 11)], outline="#DADADA", width=1)
    draw_header(d, paper["subject"], paper["title"])
    draw_seal_line(d)

    f_no = font(20, bold=True)
    f_item = font(20)
    for idx, (no, lines) in enumerate(paper["items"]):
        top = ITEM_TOPS[idx]
        d.text((80, top), no, font=f_no, fill="#111111")
        y = top
        for line in lines:
            d.text((126, y), line, font=f_item, fill="#1A1A1A")
            y += 38
        if idx < len(paper["items"]) - 1:
            d.line([(80, top + ITEM_H), (920, top + ITEM_H)], fill="#EFEFEF", width=1)

    # 页脚
    f_foot = font(14)
    foot = f"{paper['title']}  ·  第 1 页  共 1 页"
    fw = d.textlength(foot, font=f_foot)
    d.text(((W - fw) / 2, H - 54), foot, font=f_foot, fill="#9A9A9A")
    return img


def processed_variant(img: Image.Image) -> Image.Image:
    """模拟 OpenCV 预处理效果：轻微去饱和 + 提对比，保持可读。"""
    gray = img.convert("L").convert("RGB")
    blended = Image.blend(img, gray, 0.18)
    return ImageEnhance.Contrast(blended).enhance(1.12)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    for paper in PAPERS:
        img = make_page(paper)
        raw_path = os.path.join(OUT_DIR, f"{paper['name']}.png")
        proc_path = os.path.join(OUT_DIR, f"{paper['name']}-processed.png")
        img.save(raw_path, "PNG", optimize=True)
        processed_variant(img).save(proc_path, "PNG", optimize=True)
        print(f"{paper['name']:10} raw={os.path.getsize(raw_path):>7} proc={os.path.getsize(proc_path):>7} -> {raw_path}")
    print("\nbbox 排版：", [(t, t + ITEM_H) for t in ITEM_TOPS])


if __name__ == "__main__":
    main()
