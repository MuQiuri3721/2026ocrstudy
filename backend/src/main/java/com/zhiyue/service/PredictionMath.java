package com.zhiyue.service;

import java.util.List;

/**
 * 预测与校准的纯计算部分，脱离 Spring 以便单测。
 */
public final class PredictionMath {

    /** 90% 区间的正态分位点。 */
    public static final double Z90 = 1.6449;

    /** 单门先修缺口能解释的增益份额（经验常数，写在假设说明里）。 */
    public static final double SHARE_PER_PREREQ = 0.5;

    private PredictionMath() {
    }

    /**
     * 把握度：区间越窄越有把握。
     * 使用 Beta 近似的标准差 sqrt(p(1-p)/(n+1))，n 为证据量（先把均值拉回 0.5 的先验）。
     */
    public static double confidence(double mastery, double evidence) {
        double p = clamp(mastery);
        double n = Math.max(evidence, 0);
        double sd = Math.sqrt(Math.max(p * (1 - p), 0) / (n + 1));
        double width = 2 * Z90 * sd;
        return round(clamp(1 - width));
    }

    public static double lower(double mastery, double evidence) {
        return round(lowerRaw(mastery, evidence));
    }

    public static double upper(double mastery, double evidence) {
        return round(upperRaw(mastery, evidence));
    }

    private static double lowerRaw(double mastery, double evidence) {
        double p = clamp(mastery);
        double sd = Math.sqrt(Math.max(p * (1 - p), 0) / (Math.max(evidence, 0) + 1));
        return clamp(p - Z90 * sd);
    }

    private static double upperRaw(double mastery, double evidence) {
        double p = clamp(mastery);
        double sd = Math.sqrt(Math.max(p * (1 - p), 0) / (Math.max(evidence, 0) + 1));
        return clamp(p + Z90 * sd);
    }

    /** 预测分档：按把握度与掌握度给一个可读标签。 */
    public static String level(double mastery, double confidence) {
        if (confidence < 0.35) {
            return "证据不足";
        }
        if (mastery >= 0.8) {
            return "已掌握";
        }
        if (mastery >= 0.6) {
            return "接近掌握";
        }
        if (mastery >= 0.4) {
            return "半懂";
        }
        return "薄弱";
    }

    /** 期望校准误差：把预测按区间分桶，比较每桶的预测均值与实际均值。 */
    public static double ece(List<double[]> pairs, int bins) {
        if (pairs == null || pairs.isEmpty()) {
            return 0;
        }
        int bucketCount = Math.max(bins, 1);
        double[] sumPredicted = new double[bucketCount];
        double[] sumActual = new double[bucketCount];
        int[] counts = new int[bucketCount];
        for (double[] pair : pairs) {
            double predicted = clamp(pair[0]);
            double actual = clamp(pair[1]);
            int idx = Math.min((int) Math.floor(predicted * bucketCount), bucketCount - 1);
            sumPredicted[idx] += predicted;
            sumActual[idx] += actual;
            counts[idx]++;
        }
        double total = pairs.size();
        double result = 0;
        for (int i = 0; i < bucketCount; i++) {
            if (counts[i] == 0) {
                continue;
            }
            double gap = Math.abs(sumPredicted[i] / counts[i] - sumActual[i] / counts[i]);
            result += gap * counts[i] / total;
        }
        return round(result);
    }

    /**
     * 先修补齐后的投影：缺口越大、能补的空间越大，但增益随先修数量边际递减（不是线性相加）。
     *
     * <p>cap = 1 - Π(1 - gap_i/target)，即“至少有一门先修拖后腿”的联合概率；
     * projected = current + (1 - current) × transfer × cap。</p>
     */
    public static double projected(double current, List<Double> prerequisiteLevels, double targetLevel,
                                   double transfer) {
        double cap = gapCap(prerequisiteLevels, targetLevel);
        return round(clamp(current + (1 - current) * transfer * cap));
    }

    /** 某一门先修单独补齐时，对目标知识点的边际贡献（留一法）。 */
    public static double marginal(double current, List<Double> prerequisiteLevels, int index,
                                  double targetLevel, double transfer) {
        if (index < 0 || index >= prerequisiteLevels.size()) {
            return 0;
        }
        double full = projected(current, prerequisiteLevels, targetLevel, transfer);
        List<Double> without = new java.util.ArrayList<>(prerequisiteLevels);
        without.remove(index);
        double rest = projected(current, without, targetLevel, transfer);
        return round(Math.max(full - rest, 0));
    }

    private static double gapCap(List<Double> prerequisiteLevels, double targetLevel) {
        double target = Math.max(targetLevel, 1e-9);
        double remain = 1.0;
        for (Double level : prerequisiteLevels) {
            double gap = Math.max(target - (level == null ? 0 : level), 0);
            // 单门先修最多解释一半的增益，多门叠加后再逼近上限：既单调又边际递减。
            double share = Math.min(gap / target, 1) * SHARE_PER_PREREQ;
            remain *= (1 - share);
        }
        return round(clamp(1 - remain));
    }

    public static double clamp(double value) {
        return Math.max(0, Math.min(1, value));
    }

    public static double round(double value) {
        return Math.round(value * 1000d) / 1000d;
    }
}
