# 五维认知画像 · 计算方法与口径说明

> 位置：`backend/src/main/java/com/zhiyue/service/LearnerProfileService.java:176-213`
> 所有分数落在 0–100，**确定性公式，不含随机、不调用大模型**。

## 输入数据

| 输入 | 来源表 | 说明 |
|---|---|---|
| `avgMastery` | `mastery` | 该用户已评估知识点的掌握度均值（0–1）；一条都没有时取 0.5 |
| `errCounts` | `question_analysis` | 按 `error_type` 计数（概念混淆/概念不清/计算失误/步骤遗漏/审题偏差/读图错误…） |
| `totalErrors` | 同上 | 归因总条数 |
| `wrongOrHalf` | `question` | 错题 + 半对题数量 |
| `questions.size()` | `question` | 全部题目数 |
| `snapshots` | `mastery_snapshot` | 每次掌握度更新前后的快照 |
| `downstreamCount` | 知识点先修图 | 某知识点作为先修节点的下游数量 |
| `reviews` / `dueReviews` | `review_item` | FSRS 复习项 / 已到期项 |
| `avgStability` | `review_item.stability` | 平均稳定度，空时取 1.5 |

## 五个维度

### 1. 概念精准度
```
概念错误占比 = conceptErr / totalErrors          （无错题时取 0）
概念精准度   = clamp(avgMastery×100 − 概念错误占比×28 + 12)
```
- `+12` 是基线偏移，保证零错题时不会低于 12 分
- 权重 28 来自「概念混淆占错因权重最高」的业务判断（与错因分类等级一致）

### 2. 运算稳定性
```
运算稳定性 = clamp(86 − 计算类错因占比×36 − 错题率×10)
```
- 基线 86 对应「没有计算问题」的默认状态
- 错题率 = `wrongOrHalf / questions.size()`

### 3. 知识迁移力
```
平均增益 = Σ(mastery_after − mastery_before) / 快照条数     （无快照时取 0）
知识迁移力 = clamp(58 + avgMastery×26 + 平均增益×80)
```
- 平均增益来自 `mastery_snapshot`，反映**同一知识点**在多次评估后的走势
- 无快照时用常量 +4 起步

### 4. 前置基础牢固度
```
先修均分 = 下游数 > 0 的知识点的 avgMastery     （无先修节点时退化为 avgMastery）
前置基础牢固度 = clamp(先修均分×100 + 6)
```

### 5. 记忆保持力
```
记忆分 = min(100, 42 + ln(1 + avgStability)×22)
按期率 = max(0.25, 1 − 到期数×0.45 / max(1, 复习总数))   （无复习项时取 0.72）
记忆保持力 = clamp(记忆分×0.65 + 按期率×35)
```

## 必须说明的三条口径

1. **数据不足时的默认值不是真实测量**。无掌握度记录时 `avgMastery=0.5`，会得到约 50 分左右的画像；界面应同时显示「样本不足」。
2. **不是标准化量表**。这五维是「由业务数据推导的启发式指标」，不是心理学量表，不能跨用户直接比较；交付时不要声称「测量了学生的认知能力」。
3. **可复现**。同样的库数据、同样的公式，结果一定相同；这一点在答辩时值得强调——与「大模型编一个画像」是本质区别。

## 想继续升级的方向

- 用真实测验数据对权重做校准（当前是经验值，没有拟合）
- 为先修/迁移两维补「跨知识点迁移」的实测样本
- 在接口返回里附带每个维度的样本量，前端据此标注「证据充足/不足」

## 相关接口

- `GET /api/profile/overview` → `dimensions: [{name, score, basis}]`
- `GET /api/mastery/prediction` → 逐知识点 90% 置信区间与掌握度
- `GET /api/mastery/what-if/{code}` → 先修补到 80% 后的反事实增量
