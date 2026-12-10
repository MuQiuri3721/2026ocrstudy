"""生成 cs_408 大学计算机专业基础原创考点（4 科 × 24 点 = 96 点）。"""
from __future__ import annotations

import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
OUTPUT = PROJECT_ROOT / "data" / "knowledge" / "subjects" / "cs_408" / "taxonomy.json"

MODULES = {
    "数据结构": {
        "prefix": "DS",
        "names": [
            "线性表", "顺序表", "链表", "栈", "队列", "双端队列", "串", "树",
            "二叉树", "二叉搜索树", "平衡二叉树", "堆", "哈夫曼树", "图", "图的遍历",
            "最小生成树", "最短路径", "拓扑排序", "关键路径", "查找", "散列表", "排序",
            "归并排序", "快速排序",
        ],
        "prerequisites": [
            [], [0], [0], [0], [0], [4], [0], [0], [7], [8], [9], [8], [8], [7],
            [13], [13, 14], [13, 14], [13, 14], [17], [1, 2], [19], [1], [21], [21],
        ],
    },
    "计算机组成原理": {
        "prefix": "CO",
        "names": [
            "冯诺依曼结构", "二进制编码", "定点数", "浮点数", "指令格式", "寻址方式",
            "CPU", "控制器", "运算器", "寄存器", "总线", "存储器层次", "主存", "Cache",
            "页表", "虚拟存储器", "中断", "DMA", "输入输出", "磁盘", "流水线",
            "指令周期", "校验码", "RISC与CISC",
        ],
        "prerequisites": [
            [], [], [1], [2], [1], [4], [0, 4], [6], [6, 2], [6], [0], [6], [11],
            [11, 1], [12], [14, 13], [6], [6], [16, 17], [18], [21], [4, 6], [1], [4],
        ],
    },
    "操作系统": {
        "prefix": "OS",
        "names": [
            "操作系统概述", "进程", "线程", "进程状态", "进程调度", "同步与互斥",
            "信号量", "死锁", "内存管理", "分页", "分段", "虚拟内存", "页面置换",
            "文件系统", "目录", "磁盘调度", "IO管理", "中断处理", "系统调用",
            "并发控制", "银行家算法", "生产者消费者", "读者写者", "缓冲管理",
        ],
        "prerequisites": [
            [], [0], [1], [1], [3], [1], [5], [6], [0], [8], [8], [9, 10], [11],
            [0], [13], [13], [0], [16], [0], [5], [7], [6], [6], [16],
        ],
    },
    "计算机网络": {
        "prefix": "NET",
        "names": [
            "网络体系结构", "OSI模型", "TCP/IP模型", "物理层", "数据链路层", "以太网",
            "网络层", "IP协议", "路由", "传输层", "TCP", "UDP", "可靠传输",
            "流量控制", "拥塞控制", "应用层", "HTTP", "DNS", "网络安全", "加密",
            "数字签名", "无线网络", "套接字", "有限状态机",
        ],
        "prerequisites": [
            [], [0], [0], [0], [3], [4], [2], [6], [7], [2], [9], [9], [10], [10],
            [10], [2], [15, 10], [15, 11], [15], [18], [19], [3, 4], [9, 10], [0],
        ],
    },
}

DESCRIPTION_TEMPLATES = {
    "数据结构": "{name}是数据结构课程的核心考点，需掌握逻辑结构、存储实现、基本操作复杂度与典型应用。",
    "计算机组成原理": "{name}是计算机组成原理的核心考点，需掌握硬件组成、数据表示、时序与性能分析方法。",
    "操作系统": "{name}是操作系统的核心考点，需掌握资源管理机制、并发控制与典型系统调用行为。",
    "计算机网络": "{name}是计算机网络的核心考点，需掌握协议分层、报文交互与可靠性/性能分析。",
}

CROSS_EDGES = {
    "CS408-OS-004": ["CS408-DS-005", "CS408-DS-012"],
    "CS408-OS-011": ["CS408-CO-014"],
    "CS408-OS-012": ["CS408-CO-014"],
    "CS408-NET-008": ["CS408-DS-014", "CS408-DS-017"],
    "CS408-NET-012": ["CS408-NET-024", "CS408-DS-005"],
}


def _code(module: str, index: int) -> str:
    return f"CS408-{MODULES[module]['prefix']}-{index + 1:03d}"


def build_taxonomy() -> dict:
    points = []
    for module, config in MODULES.items():
        prefix = config["prefix"]
        for index, name in enumerate(config["names"]):
            code = _code(module, index)
            prerequisites = [
                _code(module, dependency) for dependency in config["prerequisites"][index]
            ]
            prerequisites.extend(CROSS_EDGES.get(code, []))
            points.append(
                {
                    "code": code,
                    "name": name,
                    "module": module,
                    "stage": "大学",
                    "grade": None,
                    "chapter": module,
                    "curriculum_ref": f"CS408-{prefix}",
                    "exam_weight": 1.3 if index < 8 else 1.1,
                    "prerequisites": list(dict.fromkeys(prerequisites)),
                    "description": DESCRIPTION_TEMPLATES[module].format(name=name),
                    "mastery_criteria": [
                        f"能准确解释{name}的定义、组成与适用边界。",
                        f"能完成与{name}相关的典型计算、推导或协议过程分析。",
                        f"能识别{name}的常见错误并给出排查思路。",
                    ],
                    "diagnostic_question": {
                        "question": f"请说明{name}的核心机制，并给出一个典型应用场景。",
                        "answer": f"围绕{module}的基本原理说明{name}的关键步骤与适用条件。",
                    },
                    "root_reason": f"{name}的常见错误是混淆适用条件与边界，需要结合前置知识逐步验证。",
                    "has_math_formula": module in {"数据结构", "计算机组成原理"},
                }
            )
    return {
        "subject": "cs_408",
        "version": "cs408-original-v1",
        "source": "self-authored",
        "sourceLicense": "Apache-2.0",
        "stage": "大学",
        "category": "University",
        "points": points,
    }


def main() -> None:
    taxonomy = build_taxonomy()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(taxonomy, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"GENERATED cs_408 points={len(taxonomy['points'])} -> {OUTPUT}")


if __name__ == "__main__":
    main()
