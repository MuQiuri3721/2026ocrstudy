"""各学科离线演示题目模板（mock OCR 模式使用）。"""
from __future__ import annotations

DEMO_QUESTIONS: dict[str, list[str]] = {
    "math_high": [
        "1. 已知函数 f(x)=x^2-4x+3，求单调递减区间。",
        "2. 求函数 g(x)=sin x 在 [0, 2π] 上的最大值。",
        "3. 解方程 log2(x-1)=3。",
    ],
    "math_junior": [
        "1. 解一元二次方程 x^2-5x+6=0。",
        "2. 已知一次函数 y=2x+1，求 x=3 时的函数值。",
        "3. 在直角三角形中，两直角边为 3 和 4，求斜边长度。",
    ],
    "physics_high": [
        "1. 质量为 2kg 的物体受水平恒力 6N 作用，求加速度。",
        "2. 小球做匀速圆周运动时，向心加速度的方向指向哪里？",
        "3. 闭合回路磁通量增加时，如何用楞次定律判断感应电流方向？",
    ],
    "chemistry_high": [
        "1. 配平化学方程式 Fe + O2 -> Fe3O4，并说明依据。",
        "2. 说明酸碱中和反应的实质与离子方程式。",
        "3. 计算 0.1 mol/L 盐酸溶液的 pH 值。",
    ],
    "english_high": [
        "1. 英语一般过去时的构成规则和常见时间标志是什么？",
        "2. 说明定语从句中 which 与 that 的使用区别。",
        "3. 将被动语态 The book was written by him 改写为主动语态。",
    ],
    "chinese_high": [
        "1. 分析《赤壁赋》中景、情、理交融的写作手法。",
        "2. 说明文言文中宾语前置的常见类型。",
        "3. 概括议论文中心论点的提炼方法。",
    ],
    "cs_408": [
        "1. 虚拟内存页表项中的有效位与访问位分别起什么作用？",
        "2. 堆的插入与删除堆顶操作的时间复杂度是多少？",
        "3. TCP 如何通过序号、确认与重传实现可靠传输？",
    ],
}

SUBJECT_LABELS = {
    "math_high": "高中数学",
    "math_junior": "初中数学",
    "math_primary": "小学数学",
    "physics_high": "高中物理",
    "physics_junior": "初中物理",
    "chemistry_high": "高中化学",
    "chemistry_junior": "初中化学",
    "biology_high": "高中生物",
    "biology_junior": "初中生物",
    "english_high": "高中英语",
    "english_junior": "初中英语",
    "english_primary": "小学英语",
    "chinese_high": "高中语文",
    "chinese_junior": "初中语文",
    "chinese_primary": "小学语文",
    "geography_high": "高中地理",
    "geography_junior": "初中地理",
    "history_high": "高中历史",
    "history_junior": "初中历史",
    "morality_primary": "小学道德与法治",
    "morality_junior": "初中道德与法治",
    "politics_high": "高中思想政治",
    "science_primary": "小学科学",
    "cs_408": "计算机专业基础 408",
}

DEMO_BBOXES = (
    (80, 120, 900, 180),
    (80, 320, 900, 380),
    (80, 520, 900, 580),
)


def demo_questions(subject: str | None) -> list[str]:
    return DEMO_QUESTIONS.get(subject or "math_high", DEMO_QUESTIONS["math_high"])


def subject_label(subject: str | None) -> str:
    return SUBJECT_LABELS.get(subject or "math_high", "高中数学")
