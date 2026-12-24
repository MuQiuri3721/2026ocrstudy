"""CS 408 及理工科高频同义词/概念关联扩展（仅用于 BM25 稀疏检索通道）。"""

from __future__ import annotations

import re

# (触发词组, 扩展同义词/关联概念词组)
_CS408_SYNONYMS: tuple[tuple[tuple[str, ...], str], ...] = (
    (("抖动", "颠簸", "thrashing"), "页面置换 缺页率 工作集 内存不足"),
    (("死锁", "deadlock"), "互斥 占有且等待 不可剥夺 循环等待 银行家算法"),
    (("信号量", "pv操作", "pv", "semaphore"), "进程同步 互斥 wait signal 阻塞"),
    (("虚拟内存", "快表", "tlb", "页表"), "页面置换 lru opt fifo 缺页中断 多级页表"),
    (("系统调用", "用户态", "内核态", "trap"), "中断 异常 陷入 特权指令"),
    (("磁盘调度", "电梯算法", "scan"), "c-scan sstf fcfs 寻道时间 旋转延迟"),
    (("三次握手", "四次挥手", "time_wait", "tcp"), "syn ack fin 滑动窗口 流量控制 拥塞控制"),
    (("拥塞控制", "慢开始", "拥塞避免", "快重传"), "cwnd ssthresh 快恢复 拥塞窗口"),
    (("路由", "rip", "ospf", "bgp"), "距离向量 链路状态 dijkstra 自治系统"),
    (("cidr", "子网掩码", "路由聚合"), "无分类编址 最长前缀匹配 网络号 主机号"),
    (("cache", "高速缓存", "命中率"), "直接映射 全相联 组相联 写回 写直达 局部性"),
    (("流水线", "冒险", "旁路", "转发"), "结构冒险 数据冒险 控制冒险 停顿 分支预测"),
    (("ieee754", "浮点数", "规格化"), "阶码 尾数 移码 隐藏位 溢出"),
    (("补码", "双符号位", "溢出"), "变形补码 原码 反码 模2补码"),
    (("平衡二叉树", "avl", "红黑树"), "平衡因子 左旋 右旋 旋转调整"),
    (("b树", "b+树", "b-tree"), "多路平衡查找树 索引 阶数 叶子节点"),
    (("最小生成树", "prim", "kruskal"), "mst 贪心 连通网 权值和"),
    (("最短路径", "dijkstra", "floyd"), "bfs 拓扑排序 关键路径 aoe"),
    (("散列表", "哈希表", "冲突", "拉链法"), "装填因子 线性探测 开放定址 再散列"),
    (("快速排序", "堆排序", "归并排序"), "稳定性 时间复杂度 空间复杂度 枢轴 建堆"),
)

_STEM_SYNONYMS: tuple[tuple[tuple[str, ...], str], ...] = (
    (("洛必达", "泰勒", "麦克劳林"), "未定式 极限 等价无穷小 展开"),
    (("格林公式", "高斯公式", "斯托克斯"), "曲线积分 曲面积分 散度 旋度 通量"),
    (("特征值", "特征向量", "对角化"), "实对称矩阵 正交矩阵 相似 秩 迹"),
    (("极大似然", "矩估计", "无偏"), "似然函数 点估计 置信区间 假设检验"),
)

_SUBJECT_CS408 = {"cs_408", "408", "cs408"}


def _matches_trigger(lower: str, trigger: str) -> bool:
    if trigger.isascii():
        return bool(re.search(rf"\b{re.escape(trigger)}\b", lower))
    return trigger in lower


def expand_query(query: str, subject: str | None = None) -> str:
    """对查询文本做轻量同义词扩展，仅供 BM25 词袋打分使用，不改变向量查询。"""
    q = (query or "").strip()
    if not q:
        return q
    lower = q.lower()
    extras: list[str] = []

    if subject in _SUBJECT_CS408 or subject is None:
        rules = _CS408_SYNONYMS + _STEM_SYNONYMS
    else:
        rules = _STEM_SYNONYMS

    for triggers, expansion in rules:
        if any(_matches_trigger(lower, t) for t in triggers):
            extras.append(expansion)

    if not extras:
        return q
    return f"{q} {' '.join(extras)}"
