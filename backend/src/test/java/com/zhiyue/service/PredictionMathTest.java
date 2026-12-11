package com.zhiyue.service;

import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class PredictionMathTest {

    @Test
    void confidenceGrowsWithEvidence() {
        double few = PredictionMath.confidence(0.7, 0.5);
        double many = PredictionMath.confidence(0.7, 40);
        assertTrue(many > few, "证据越多，把握度应越高");
        assertTrue(few < 0.35, "证据不足时把握度应很低");
        assertTrue(many > 0.7, "证据充足时把握度应较高");
    }

    @Test
    void intervalWidensWhenEvidenceIsThin() {
        double narrow = PredictionMath.upper(0.5, 100) - PredictionMath.lower(0.5, 100);
        double wide = PredictionMath.upper(0.5, 1) - PredictionMath.lower(0.5, 1);
        assertTrue(wide > narrow);
        assertTrue(PredictionMath.lower(0.5, 1) >= 0);
        assertTrue(PredictionMath.upper(0.5, 1) <= 1);
    }

    @Test
    void calibrationIsZeroWhenPredictionsMatchOutcomes() {
        List<double[]> perfect = List.of(
                new double[]{0.2, 0.2}, new double[]{0.6, 0.6}, new double[]{0.9, 0.9});
        assertEquals(0.0, PredictionMath.ece(perfect, 5), 1e-9);
    }

    @Test
    void calibrationGrowsWhenOverconfident() {
        List<double[]> optimistic = List.of(
                new double[]{0.9, 0.3}, new double[]{0.9, 0.4}, new double[]{0.8, 0.2});
        assertTrue(PredictionMath.ece(optimistic, 5) > 0.3);
    }

    @Test
    void projectionRespectsGapsAndClamp() {
        // 一门先修 0.5、目标 0.8：share = 0.375*0.5 = 0.1875，增益 = 0.5*0.35*0.1875 ≈ 0.033
        assertEquals(0.533, PredictionMath.projected(0.5, List.of(0.5), 0.8, 0.35), 1e-9);
        // 三门全缺：cap = 1 - 0.5^3 = 0.875，增益 = 0.5*0.35*0.875 ≈ 0.153
        assertEquals(0.653, PredictionMath.projected(0.5, List.of(0.0, 0.0, 0.0), 0.8, 0.35), 1e-9);
        // 两门全缺：cap = 0.75
        assertEquals(0.963, PredictionMath.projected(0.95, List.of(0.0, 0.0), 0.8, 0.35), 1e-9);
        // 先修已达标时不应有增量
        assertEquals(0.5, PredictionMath.projected(0.5, List.of(0.9), 0.8, 0.35), 1e-9);
    }

    @Test
    void projectionIsSubLinearInPrerequisiteCount() {
        double one = PredictionMath.projected(0.5, List.of(0.0), 0.8, 0.35);
        double three = PredictionMath.projected(0.5, List.of(0.0, 0.0, 0.0), 0.8, 0.35);
        assertTrue(three > one, "多一门先修缺口应略微增加");
        assertTrue(three - one < 0.1, "增益必须边际递减，不能三门直接相加");
    }

    @Test
    void marginalContributionIsNonNegativeAndBounded() {
        List<Double> levels = List.of(0.0, 0.5, 0.78);
        double full = PredictionMath.projected(0.42, levels, 0.8, 0.35);
        for (int i = 0; i < levels.size(); i++) {
            double m = PredictionMath.marginal(0.42, levels, i, 0.8, 0.35);
            assertTrue(m >= 0, "边际贡献不能为负");
            assertTrue(m <= full - 0.42 + 1e-9, "单门贡献不能超过总增益");
        }
    }

    @Test
    void levelLabelsAreOrdered() {
        assertEquals("证据不足", PredictionMath.level(0.5, 0.1));
        assertEquals("薄弱", PredictionMath.level(0.2, 0.9));
        assertEquals("半懂", PredictionMath.level(0.5, 0.9));
        assertEquals("接近掌握", PredictionMath.level(0.7, 0.9));
        assertEquals("已掌握", PredictionMath.level(0.9, 0.9));
    }
}
