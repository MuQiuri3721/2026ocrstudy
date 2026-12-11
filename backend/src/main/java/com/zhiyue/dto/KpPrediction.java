package com.zhiyue.dto;

import java.util.List;

/**
 * 可校准预测：每个知识点给出「下次答对概率」及其把握度与置信区间。
 *
 * <p>与只看一个掌握度数字相比，这里额外回答两件事：
 * 1) 这个估计有多可信（区间越窄，把握度越高）；
 * 2) 历史预测是否准（校准误差 ECE，用“预测过、随后真实考到”的样本回测）。</p>
 */
public record KpPrediction(
        List<Item> items,
        Calibration calibration,
        String model
) {

    public record Item(
            String kpCode,
            String name,
            double mastery,
            double confidence,
            double lower,
            double upper,
            double evidence,
            String chapter,
            double examWeight,
            String level
    ) {
    }

    public record Calibration(
            int samples,
            double ece,
            List<Bin> bins,
            String note
    ) {
    }

    public record Bin(String range, int count, double predicted, double actual, double gap) {
    }
}
