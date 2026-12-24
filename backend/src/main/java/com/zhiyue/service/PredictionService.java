package com.zhiyue.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.zhiyue.common.BizException;
import com.zhiyue.dto.KpPrediction;
import com.zhiyue.dto.WhatIfResult;
import com.zhiyue.entity.KnowledgePoint;
import com.zhiyue.entity.KpDependency;
import com.zhiyue.entity.Mastery;
import com.zhiyue.entity.MasterySnapshot;
import com.zhiyue.mapper.KnowledgePointMapper;
import com.zhiyue.mapper.KpDependencyMapper;
import com.zhiyue.mapper.MasteryMapper;
import com.zhiyue.mapper.MasterySnapshotMapper;
import org.springframework.stereotype.Service;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.Deque;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * 可校准预测与 What-if 复盘沙盘。
 *
 * <p>预测不是再给一个数字，而是给「概率 + 区间 + 把握度」，并用历史快照回测校准误差；
 * 沙盘不是拍脑袋，而是把先修缺口按固定传导系数折算，逐条列出贡献。</p>
 */
@Service
public class PredictionService {

    /** 先修缺口折算到目标知识点的传导系数（可解释的固定假设，不是拟合结果）。 */
    public static final double TRANSFER = 0.35;
    /** 假设学生把先修补到该水平。 */
    public static final double TARGET_LEVEL = 0.8;
    private static final int MAX_DEPTH = 3;
    private static final int CALIBRATION_BINS = 5;

    private final MasteryMapper masteryMapper;
    private final MasterySnapshotMapper snapshotMapper;
    private final KnowledgePointMapper knowledgePointMapper;
    private final KpDependencyMapper dependencyMapper;

    public PredictionService(MasteryMapper masteryMapper,
                             MasterySnapshotMapper snapshotMapper,
                             KnowledgePointMapper knowledgePointMapper,
                             KpDependencyMapper dependencyMapper) {
        this.masteryMapper = masteryMapper;
        this.snapshotMapper = snapshotMapper;
        this.knowledgePointMapper = knowledgePointMapper;
        this.dependencyMapper = dependencyMapper;
    }

    public KpPrediction predict(String subject) {
        List<Mastery> records = masteryMapper.selectList(null);
        Map<String, KnowledgePoint> points = loadPoints(records.stream().map(Mastery::getKpCode).toList());

        List<KpPrediction.Item> items = new ArrayList<>();
        for (Mastery record : records) {
            KnowledgePoint point = points.get(record.getKpCode());
            if (subject != null && !subject.isBlank()) {
                if (point == null || !subject.equals(point.getSubject())) {
                    continue;
                }
            }
            double mastery = record.getScore() == null ? 0 : record.getScore().doubleValue();
            double evidence = record.getEvidence() == null ? 0 : record.getEvidence().doubleValue();
            double confidence = PredictionMath.confidence(mastery, evidence);
            items.add(new KpPrediction.Item(
                    record.getKpCode(),
                    point == null ? record.getKpCode() : point.getName(),
                    PredictionMath.round(mastery),
                    confidence,
                    PredictionMath.lower(mastery, evidence),
                    PredictionMath.upper(mastery, evidence),
                    evidence,
                    point == null ? null : point.getChapter(),
                    point == null || point.getExamWeight() == null ? 1.0 : point.getExamWeight().doubleValue(),
                    PredictionMath.level(mastery, confidence)
            ));
        }
        items.sort(Comparator.comparingDouble(KpPrediction.Item::confidence));

        return new KpPrediction(items, calibration(subject), "贝叶斯区间 + Beta 近似（证据量做伪计数）");
    }

    KpPrediction.Calibration calibration() {
        return calibration(null);
    }

    KpPrediction.Calibration calibration(String subject) {
        List<String> subjectKps = null;
        if (subject != null && !subject.isBlank() && !"all".equalsIgnoreCase(subject)) {
            subjectKps = knowledgePointMapper.selectList(new LambdaQueryWrapper<KnowledgePoint>()
                            .eq(KnowledgePoint::getSubject, subject.trim()))
                    .stream().map(KnowledgePoint::getCode).toList();
            if (subjectKps.isEmpty()) {
                return new KpPrediction.Calibration(0, 0.0, bins(List.of()),
                        "还没有「预测过、随后真实考到」的样本，先积累几次练习再回测");
            }
        }
        List<MasterySnapshot> snapshots = snapshotMapper.selectList(
                new LambdaQueryWrapper<MasterySnapshot>()
                        .in(subjectKps != null, MasterySnapshot::getKpCode, subjectKps)
                        .orderByDesc(MasterySnapshot::getCreatedAt)
                        .last("limit 500"));
        List<double[]> pairs = new ArrayList<>();
        for (MasterySnapshot snapshot : snapshots) {
            if (snapshot.getMasteryBefore() == null || snapshot.getExamScore() == null) {
                continue;
            }
            pairs.add(new double[]{snapshot.getMasteryBefore().doubleValue(), snapshot.getExamScore().doubleValue()});
        }
        double ece = PredictionMath.ece(pairs, CALIBRATION_BINS);
        List<KpPrediction.Bin> bins = bins(pairs);

        String note = pairs.isEmpty()
                ? "还没有「预测过、随后真实考到」的样本，先积累几次练习再回测"
                : String.format("用 %d 条历史快照回测：预测与实际的期望误差 %.3f（越小越准）", pairs.size(), ece);
        return new KpPrediction.Calibration(pairs.size(), ece, bins, note);
    }

    private List<KpPrediction.Bin> bins(List<double[]> pairs) {
        double[] sumPredicted = new double[CALIBRATION_BINS];
        double[] sumActual = new double[CALIBRATION_BINS];
        int[] counts = new int[CALIBRATION_BINS];
        for (double[] pair : pairs) {
            int idx = Math.min((int) Math.floor(PredictionMath.clamp(pair[0]) * CALIBRATION_BINS), CALIBRATION_BINS - 1);
            sumPredicted[idx] += pair[0];
            sumActual[idx] += pair[1];
            counts[idx]++;
        }
        List<KpPrediction.Bin> result = new ArrayList<>();
        for (int i = 0; i < CALIBRATION_BINS; i++) {
            if (counts[i] == 0) {
                continue;
            }
            double predicted = PredictionMath.round(sumPredicted[i] / counts[i]);
            double actual = PredictionMath.round(sumActual[i] / counts[i]);
            result.add(new KpPrediction.Bin(
                    String.format("%.1f-%.1f", i / (double) CALIBRATION_BINS, (i + 1) / (double) CALIBRATION_BINS),
                    counts[i], predicted, actual, PredictionMath.round(Math.abs(predicted - actual))));
        }
        return result;
    }

    public WhatIfResult whatIf(String kpCode) {
        List<Mastery> records = masteryMapper.selectList(null);
        Map<String, Mastery> masteryByKp = new HashMap<>();
        for (Mastery record : records) {
            masteryByKp.put(record.getKpCode(), record);
        }
        double current = masteryByKp.containsKey(kpCode) && masteryByKp.get(kpCode).getScore() != null
                ? masteryByKp.get(kpCode).getScore().doubleValue() : 0;
        List<KpDependency> edges = dependencyMapper.selectList(null);
        Map<String, List<String>> prereqOf = new HashMap<>();
        for (KpDependency edge : edges) {
            prereqOf.computeIfAbsent(edge.getTopicId(), key -> new ArrayList<>()).add(edge.getPrerequisiteId());
        }

        List<String> prereqCodes = collectPrerequisites(kpCode, prereqOf);
        // 先修节点往往还没有掌握度记录，必须单独补查名称，否则沙盘里只能显示 kpCode
        Set<String> needPoints = new LinkedHashSet<>(masteryByKp.keySet());
        needPoints.add(kpCode);
        needPoints.addAll(prereqCodes);
        Map<String, KnowledgePoint> points = loadPoints(new ArrayList<>(needPoints));
        // 知识点不存在就明确 404，别用 200 + 空 steps 让调用方以为算过了
        if (!points.containsKey(kpCode)) {
            throw new BizException(404, "知识点不存在：" + kpCode);
        }
        List<WhatIfResult.Step> steps = new ArrayList<>();
        List<Double> levels = new ArrayList<>();
        for (String code : prereqCodes) {
            double value = masteryByKp.containsKey(code) && masteryByKp.get(code).getScore() != null
                    ? masteryByKp.get(code).getScore().doubleValue() : 0;
            levels.add(value);
        }
        for (int i = 0; i < prereqCodes.size(); i++) {
            String code = prereqCodes.get(i);
            double value = levels.get(i);
            if (value >= TARGET_LEVEL) {
                continue;
            }
            KnowledgePoint point = points.get(code);
            steps.add(new WhatIfResult.Step(
                    code,
                    point == null ? code : point.getName(),
                    PredictionMath.round(value),
                    PredictionMath.round(TARGET_LEVEL - value),
                    PredictionMath.marginal(current, levels, i, TARGET_LEVEL, TRANSFER),
                    point == null ? null : point.getChapter()
            ));
        }
        steps.sort(Comparator.comparingDouble(WhatIfResult.Step::contribution).reversed());
        double projected = PredictionMath.projected(current, levels, TARGET_LEVEL, TRANSFER);
        KnowledgePoint target = points.get(kpCode);

        return new WhatIfResult(
                kpCode,
                target == null ? kpCode : target.getName(),
                PredictionMath.round(current),
                projected,
                PredictionMath.round(projected - current),
                TARGET_LEVEL,
                TRANSFER,
                steps,
                "按「每门先修补到 0.8、单门最多解释一半增益、多门边际递减」估算，用于排序先修补习顺序，不是精确预测"
        );
    }

    /** 沿先修边向上 BFS，最多 3 层，避免把整张图都拉进来。 */
    private List<String> collectPrerequisites(String kpCode, Map<String, List<String>> prereqOf) {
        Set<String> visited = new LinkedHashSet<>();
        visited.add(kpCode);
        Deque<String> queue = new ArrayDeque<>();
        Deque<Integer> depth = new ArrayDeque<>();
        queue.add(kpCode);
        depth.add(0);
        while (!queue.isEmpty()) {
            String current = queue.poll();
            int currentDepth = depth.poll();
            if (currentDepth >= MAX_DEPTH) {
                continue;
            }
            for (String pre : prereqOf.getOrDefault(current, List.of())) {
                if (visited.add(pre)) {
                    queue.add(pre);
                    depth.add(currentDepth + 1);
                }
            }
        }
        visited.remove(kpCode);
        return new ArrayList<>(visited);
    }

    private Map<String, KnowledgePoint> loadPoints(List<String> codes) {
        Map<String, KnowledgePoint> points = new HashMap<>();
        if (codes.isEmpty()) {
            return points;
        }
        knowledgePointMapper.selectList(new LambdaQueryWrapper<KnowledgePoint>()
                        .in(KnowledgePoint::getCode, codes))
                .forEach(point -> points.put(point.getCode(), point));
        return points;
    }
}
