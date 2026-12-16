package com.zhiyue.service;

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
import org.junit.jupiter.api.Test;
import org.mockito.Mockito;

import java.math.BigDecimal;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;

class PredictionServiceTest {

    private final MasteryMapper masteryMapper = Mockito.mock(MasteryMapper.class);
    private final MasterySnapshotMapper snapshotMapper = Mockito.mock(MasterySnapshotMapper.class);
    private final KnowledgePointMapper kpMapper = Mockito.mock(KnowledgePointMapper.class);
    private final KpDependencyMapper depMapper = Mockito.mock(KpDependencyMapper.class);
    private final PredictionService service = new PredictionService(masteryMapper, snapshotMapper, kpMapper, depMapper);

    private static Mastery mastery(String code, Double score, Double evidence) {
        Mastery m = new Mastery();
        m.setKpCode(code);
        m.setScore(score == null ? null : BigDecimal.valueOf(score));
        m.setEvidence(evidence == null ? null : BigDecimal.valueOf(evidence));
        return m;
    }

    private static KnowledgePoint point(String code, String subject, String name, String chapter, Double weight) {
        KnowledgePoint p = new KnowledgePoint();
        p.setCode(code);
        p.setSubject(subject);
        p.setName(name);
        p.setChapter(chapter);
        p.setExamWeight(weight == null ? null : BigDecimal.valueOf(weight));
        return p;
    }

    private static MasterySnapshot snapshot(Double before, Double exam) {
        MasterySnapshot s = new MasterySnapshot();
        s.setMasteryBefore(before == null ? null : BigDecimal.valueOf(before));
        s.setExamScore(exam == null ? null : BigDecimal.valueOf(exam));
        return s;
    }

    private static KpDependency edge(String prerequisite, String topic) {
        KpDependency d = new KpDependency();
        d.setPrerequisiteId(prerequisite);
        d.setTopicId(topic);
        return d;
    }

    @Test
    void predictReturnsItemsSortedByConfidenceAndCalibration() {
        when(masteryMapper.selectList(any())).thenReturn(List.of(
                mastery("KP1", 0.7, 4.0),
                mastery("KP2", null, null),
                mastery("KP3", 0.5, 2.0)));
        when(kpMapper.selectList(any())).thenReturn(List.of(
                point("KP1", "math_high", "导数", "导数与应用", 1.2),
                point("KP3", "physics_high", "牛顿定律", "力学", null)));
        when(snapshotMapper.selectList(any())).thenReturn(List.of(
                snapshot(0.6, 0.55),
                snapshot(null, 0.4),
                snapshot(0.5, null),
                snapshot(0.9, 0.8)));

        KpPrediction all = service.predict(null);

        assertEquals(3, all.items().size());
        for (int i = 1; i < all.items().size(); i++) {
            assertTrue(all.items().get(i - 1).confidence() <= all.items().get(i).confidence());
        }
        KpPrediction.Item fallback = all.items().stream().filter(i -> "KP2".equals(i.kpCode())).findFirst().orElseThrow();
        assertEquals("KP2", fallback.name());
        assertEquals(0.0, fallback.mastery());
        assertEquals(1.0, fallback.examWeight());
        assertEquals(2, all.calibration().samples());
        assertFalse(all.calibration().bins().isEmpty());
        assertTrue(all.calibration().note().contains("2 条"));
        assertNotNull(all.model());

        KpPrediction mathOnly = service.predict("math_high");
        assertEquals(1, mathOnly.items().size());
        assertEquals("导数", mathOnly.items().get(0).name());
        assertEquals("导数与应用", mathOnly.items().get(0).chapter());
        assertEquals(1.2, mathOnly.items().get(0).examWeight());
    }

    @Test
    void calibrationWithoutSnapshotsAndEmptyRecords() {
        when(snapshotMapper.selectList(any())).thenReturn(List.of());
        when(masteryMapper.selectList(any())).thenReturn(List.of());

        KpPrediction empty = service.predict(null);

        assertTrue(empty.items().isEmpty());
        assertEquals(0, empty.calibration().samples());
        assertTrue(empty.calibration().bins().isEmpty());
        assertTrue(empty.calibration().note().contains("还没有"));
    }

    @Test
    void whatIfCollectsPrerequisitesUpToThreeLevels() {
        when(masteryMapper.selectList(any())).thenReturn(List.of(
                mastery("KP2", 0.4, 5.0),
                mastery("KP1", 0.2, 2.0),
                mastery("KP0", 0.85, 10.0),
                mastery("KPX", 0.1, 1.0)));
        when(depMapper.selectList(any())).thenReturn(List.of(
                edge("KP1", "KP2"),
                edge("KP0", "KP1"),
                edge("KPX", "KP0"),
                edge("KPY", "KPX")));
        when(kpMapper.selectList(any())).thenReturn(List.of(
                point("KP2", "math_high", "目标点", "章节A", 1.0),
                point("KP1", "math_high", "先修一", "章节B", 1.0),
                point("KP0", "math_high", "先修零", "章节C", 1.0),
                point("KPX", "math_high", "先修X", "章节D", 1.0)));

        WhatIfResult result = service.whatIf("KP2");

        assertEquals("目标点", result.name());
        assertEquals(0.4, result.current());
        assertTrue(result.projected() > result.current());
        assertTrue(result.gain() > 0);
        // KP0 已达标被跳过；KPY 超出 3 层先修范围不会进入步骤
        List<String> stepCodes = result.steps().stream().map(WhatIfResult.Step::kpCode).toList();
        assertTrue(stepCodes.contains("KP1"));
        assertTrue(stepCodes.contains("KPX"));
        assertFalse(stepCodes.contains("KP0"));
        assertFalse(stepCodes.contains("KPY"));
        for (int i = 1; i < result.steps().size(); i++) {
            assertTrue(result.steps().get(i - 1).contribution() >= result.steps().get(i).contribution());
        }
    }

    @Test
    void whatIfRejectsUnknownKnowledgePoint() {
        when(masteryMapper.selectList(any())).thenReturn(List.of());
        when(depMapper.selectList(any())).thenReturn(List.of());
        when(kpMapper.selectList(any())).thenReturn(List.of());

        BizException error = assertThrows(BizException.class, () -> service.whatIf("UNKNOWN"));

        assertEquals(404, error.getCode());
    }

    @Test
    void whatIfFallsBackWhenKnowledgePointHasNoMastery() {
        when(masteryMapper.selectList(any())).thenReturn(List.of());
        when(depMapper.selectList(any())).thenReturn(List.of());
        when(kpMapper.selectList(any())).thenReturn(List.of(
                point("KP9", "math_high", "无数据点", "章节E", 1.0)));

        WhatIfResult result = service.whatIf("KP9");

        assertEquals("无数据点", result.name());
        assertEquals(0.0, result.current());
        assertTrue(result.steps().isEmpty());
    }
}
