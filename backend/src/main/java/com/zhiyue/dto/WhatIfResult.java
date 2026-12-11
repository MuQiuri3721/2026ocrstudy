package com.zhiyue.dto;

import java.util.List;

/**
 * What-if 复盘沙盘：如果把这些先修补到目标水平，这个知识点的掌握度会到多少。
 *
 * <p>这是一条“可解释的近似”——不是重新训练模型，而是把先修缺口按固定传导系数折算成增量，
 * 每一步的贡献都列出来，学生能看到“补哪一个最值”。</p>
 */
public record WhatIfResult(
        String kpCode,
        String name,
        double current,
        double projected,
        double gain,
        double targetLevel,
        double transfer,
        List<Step> steps,
        String assumption
) {

    public record Step(
            String kpCode,
            String name,
            double mastery,
            double gap,
            double contribution,
            String chapter
    ) {
    }
}
