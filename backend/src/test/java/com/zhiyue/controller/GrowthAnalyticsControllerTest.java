package com.zhiyue.controller;

import com.zhiyue.security.JwtService;
import com.zhiyue.service.AiClient;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;

import java.sql.Timestamp;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class GrowthAnalyticsControllerTest {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @Autowired
    private JwtService jwtService;

    @MockBean
    private AiClient aiClient;

    private String authorization;
    private String otherAuthorization;

    @BeforeEach
    void setUp() {
        authorization = "Bearer " + jwtService.issue(1L, "alice");
        otherAuthorization = "Bearer " + jwtService.issue(2L, "bob");

        jdbcTemplate.update("DELETE FROM socratic_message");
        jdbcTemplate.update("DELETE FROM study_plan_checkin");
        jdbcTemplate.update("DELETE FROM review_item");
        jdbcTemplate.update("DELETE FROM mastery_snapshot");
        jdbcTemplate.update("DELETE FROM mastery");
        jdbcTemplate.update("DELETE FROM question_analysis");
        jdbcTemplate.update("DELETE FROM question_kp");
        jdbcTemplate.update("DELETE FROM question");
        jdbcTemplate.update("DELETE FROM parse_task");
        jdbcTemplate.update("DELETE FROM kp_dependency");
        jdbcTemplate.update("DELETE FROM kp_chunk");
        jdbcTemplate.update("DELETE FROM knowledge_point");
        jdbcTemplate.update("DELETE FROM file_record");

        jdbcTemplate.update("""
                INSERT INTO knowledge_point(code, subject, stage, name, chapter, exam_weight) VALUES
                ('HS-M-FUNC-001', 'math_high', '高中', '函数的概念与表示', '函数', 1.2),
                ('HS-M-DERIV-001', 'math_high', '高中', '导数与单调性', '导数', 1.4),
                ('HS-M-PROB-001', 'math_high', '高中', '概率与统计', '概率', 1.1)
                """);

        insertTask(1, "T-OLD-1", LocalDateTime.of(2026, 11, 1, 9, 0));
        insertTask(2, "T-OLD-2", LocalDateTime.of(2026, 11, 5, 9, 0));
        insertTask(3, "T-OLD-3", LocalDateTime.of(2026, 11, 9, 9, 0));

        jdbcTemplate.update("""
                INSERT INTO question(id, user_id, task_id, page_id, qid, stem, mark_type, score, full_score)
                VALUES (1, 1, 1, 1, 'Q1', '函数单调性判断', 'wrong', 0, 6),
                       (2, 1, 1, 1, 'Q2', '导数几何意义', 'wrong', 0, 6),
                       (3, 1, 2, 1, 'Q3', '函数定义域讨论', 'wrong', 0, 6),
                       (4, 1, 2, 1, 'Q4', '概率加法公式', 'wrong', 0, 6),
                       (5, 1, 2, 1, 'Q5', '函数值域求解', 'correct', 6, 6),
                       (6, 1, 3, 1, 'Q6', '函数单调区间', 'wrong', 0, 6),
                       (7, 1, 3, 1, 'Q7', '导数极值点', 'correct', 6, 6),
                       (8, 1, 2, 1, 'Q8', '概率乘法公式', 'wrong', 0, 6)
                """);
        jdbcTemplate.update("""
                INSERT INTO question_kp(user_id, question_id, kp_code, confidence) VALUES
                (1, 1, 'HS-M-FUNC-001', 0.9),
                (1, 2, 'HS-M-DERIV-001', 0.9),
                (1, 3, 'HS-M-FUNC-001', 0.9),
                (1, 4, 'HS-M-PROB-001', 0.9),
                (1, 5, 'HS-M-FUNC-001', 0.8),
                (1, 6, 'HS-M-FUNC-001', 0.9),
                (1, 7, 'HS-M-DERIV-001', 0.9),
                (1, 8, 'HS-M-PROB-001', 0.9)
                """);
        jdbcTemplate.update("""
                INSERT INTO question_analysis(user_id, task_id, question_id, error_type, claims_json,
                                              citations_json, root_cause_chain, min_support_sim, is_refused)
                VALUES (1, 1, 1, '概念混淆', '[]', '[]', '[]', 0.8, 0),
                       (1, 2, 3, '概念混淆', '[]', '[]', '[]', 0.8, 0),
                       (1, 2, 4, '计算失误', '[]', '[]', '[]', 0.7, 0),
                       (1, 2, 8, '计算失误', '[]', '[]', '[]', 0.7, 0),
                       (1, 3, 6, '概念混淆', '[]', '[]', '[]', 0.8, 0)
                """);
        jdbcTemplate.update("""
                INSERT INTO mastery(user_id, kp_code, score, evidence, evidence_status) VALUES
                (1, 'HS-M-FUNC-001', 0.780, 4.0, 'sufficient'),
                (1, 'HS-M-DERIV-001', 0.800, 3.0, 'sufficient'),
                (1, 'HS-M-PROB-001', 0.450, 2.0, 'sufficient')
                """);

        insertSnapshot(1, 1, "HS-M-FUNC-001", 0.40);
        insertSnapshot(2, 1, "HS-M-DERIV-001", 0.60);
        insertSnapshot(3, 1, "HS-M-PROB-001", 0.40);
        insertSnapshot(4, 2, "HS-M-FUNC-001", 0.55);
        insertSnapshot(5, 2, "HS-M-DERIV-001", 0.65);
        insertSnapshot(6, 2, "HS-M-PROB-001", 0.46);
        insertSnapshot(7, 3, "HS-M-FUNC-001", 0.78);
        insertSnapshot(8, 3, "HS-M-DERIV-001", 0.80);

        insertHeatmapTask(10, "T-HEAT-1", LocalDateTime.now().minusDays(2));
        insertHeatmapTask(11, "T-HEAT-2", LocalDateTime.now().minusDays(1));
        jdbcTemplate.update("""
                INSERT INTO mastery_snapshot(user_id, task_id, kp_code, exam_score, mastery_before,
                                             mastery_after, created_at)
                VALUES (1, 10, 'HS-M-PROB-001', 0.4, 0.4, 0.42, ?),
                       (1, 11, 'HS-M-PROB-001', 0.4, 0.42, 0.44, ?)
                """, Timestamp.valueOf(LocalDateTime.now().minusDays(1).withHour(10)),
                Timestamp.valueOf(LocalDateTime.now().minusDays(3).withHour(10)));
        jdbcTemplate.update("""
                INSERT INTO review_item(user_id, question_id, state, last_review, reps)
                VALUES (1, 1, 'review', ?, 1),
                       (1, 2, 'review', ?, 1)
                """, Timestamp.valueOf(LocalDateTime.now().withHour(8)),
                Timestamp.valueOf(LocalDateTime.now().minusDays(3).withHour(8)));
        jdbcTemplate.update("""
                INSERT INTO study_plan_checkin(user_id, subject, plan_day, checked, note, updated_at)
                VALUES (1, 'math_high', 1, 1, '今日完成', ?),
                       (1, 'math_high', 2, 1, '两日前完成', ?)
                """, Timestamp.valueOf(LocalDateTime.now().withHour(9)),
                Timestamp.valueOf(LocalDateTime.now().minusDays(2).withHour(9)));
        jdbcTemplate.update("""
                INSERT INTO socratic_message(user_id, question_id, role, step, content, created_at)
                VALUES (1, 1, 'user', 1, '我先判断定义域', ?)
                """, Timestamp.valueOf(LocalDateTime.now().withHour(11)));
    }

    @Test
    void examComparisonAggregatesChronologicallyAndComputesGrowth() throws Exception {
        mockMvc.perform(get("/api/analytics/exam-comparison")
                        .param("subject", "math_high")
                        .header("Authorization", authorization))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.code").value(0))
                .andExpect(jsonPath("$.data.subject").value("math_high"))
                .andExpect(jsonPath("$.data.examCount").value(3))
                .andExpect(jsonPath("$.data.exams[0].taskNo").value("T-OLD-1"))
                .andExpect(jsonPath("$.data.exams[1].taskNo").value("T-OLD-2"))
                .andExpect(jsonPath("$.data.exams[2].taskNo").value("T-OLD-3"))
                .andExpect(jsonPath("$.data.exams[0].accuracyRate").value(0.0))
                .andExpect(jsonPath("$.data.exams[1].accuracyRate").value(25.0))
                .andExpect(jsonPath("$.data.exams[2].accuracyRate").value(50.0))
                .andExpect(jsonPath("$.data.exams[0].avgMastery").value(0.5))
                .andExpect(jsonPath("$.data.exams[1].avgMastery").value(0.505))
                .andExpect(jsonPath("$.data.exams[2].avgMastery").value(0.79))
                .andExpect(jsonPath("$.data.exams[0].masteryDeltaFromPrev").value(0.0))
                .andExpect(jsonPath("$.data.exams[1].masteryDeltaFromPrev").value(0.005))
                .andExpect(jsonPath("$.data.exams[2].masteryDeltaFromPrev").value(0.285))
                .andExpect(jsonPath("$.data.exams[1].errorTypeCounts.计算失误").value(2))
                .andExpect(jsonPath("$.data.exams[1].weakKps[0].kpCode").value("HS-M-PROB-001"))
                .andExpect(jsonPath("$.data.conqueredKps[0].kpCode").value("HS-M-FUNC-001"))
                .andExpect(jsonPath("$.data.conqueredKps[1].kpCode").value("HS-M-DERIV-001"))
                .andExpect(jsonPath("$.data.recurringWeakKps[0].kpCode").value("HS-M-PROB-001"))
                .andExpect(jsonPath("$.data.recurringWeakKps[0].appearances").value(2))
                .andExpect(jsonPath("$.data.summary.accuracyDelta").value(50.0))
                .andExpect(jsonPath("$.data.summary.avgMasteryDelta").value(0.29))
                .andExpect(jsonPath("$.data.summary.conqueredCount").value(2))
                .andExpect(jsonPath("$.data.summary.recurringWeakCount").value(1))
                .andExpect(jsonPath("$.data.summary.growthVelocity").value(0.145))
                .andExpect(jsonPath("$.data.summary.bestExamTitle").value("T-OLD-3"));
    }

    @Test
    void examComparisonSupportsAllAndUnknownSubject() throws Exception {
        mockMvc.perform(get("/api/analytics/exam-comparison")
                        .header("Authorization", authorization))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.subject").value("all"))
                .andExpect(jsonPath("$.data.examCount").value(3));

        mockMvc.perform(get("/api/analytics/exam-comparison")
                        .param("subject", "physics_high")
                        .header("Authorization", authorization))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.examCount").value(0))
                .andExpect(jsonPath("$.data.summary.focusRecommendation").isNotEmpty());
    }

    @Test
    void studyHeatmapReturnsExactWindowAndRealCounts() throws Exception {
        mockMvc.perform(get("/api/analytics/study-heatmap")
                        .param("days", "7")
                        .header("Authorization", authorization))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.days").value(7))
                .andExpect(jsonPath("$.data.cells.length()").value(7))
                .andExpect(jsonPath("$.data.totalEvents").value(9))
                .andExpect(jsonPath("$.data.activeDays").value(4))
                .andExpect(jsonPath("$.data.currentStreak").value(4))
                .andExpect(jsonPath("$.data.longestStreak").value(4))
                .andExpect(jsonPath("$.data.cells[6].count").value(3))
                .andExpect(jsonPath("$.data.cells[6].level").value(2))
                .andExpect(jsonPath("$.data.cells[6].breakdown.reviews").value(1))
                .andExpect(jsonPath("$.data.cells[6].breakdown.checkins").value(1))
                .andExpect(jsonPath("$.data.cells[6].breakdown.socratic").value(1))
                .andExpect(jsonPath("$.data.cells[5].breakdown.tasks").value(1))
                .andExpect(jsonPath("$.data.cells[5].breakdown.snapshots").value(1));
    }

    @Test
    void studyHeatmapClampsDaysToSevenThroughThreeHundredSixtyFive() throws Exception {
        mockMvc.perform(get("/api/analytics/study-heatmap")
                        .param("days", "3")
                        .header("Authorization", authorization))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.days").value(7));

        mockMvc.perform(get("/api/analytics/study-heatmap")
                        .param("days", "999")
                        .header("Authorization", authorization))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.days").value(365))
                .andExpect(jsonPath("$.data.cells.length()").value(365));
    }

    @Test
    void coachReportFallsBackToDeterministicStrategyWhenAiUnavailable() throws Exception {
        mockMvc.perform(get("/api/analytics/exam-comparison")
                        .param("subject", "math_high")
                        .header("Authorization", authorization))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.coachReport.model").value("deterministic_rule"))
                .andExpect(jsonPath("$.data.coachReport.headline").value(
                        org.hamcrest.Matchers.containsString("3 份试卷")))
                .andExpect(jsonPath("$.data.coachReport.conqueredHighlights[0]").value(
                        org.hamcrest.Matchers.containsString("函数的概念与表示")))
                .andExpect(jsonPath("$.data.coachReport.persistentRisks[0]").value(
                        org.hamcrest.Matchers.containsString("概率与统计")))
                .andExpect(jsonPath("$.data.coachReport.examDayChecklist.length()").value(4))
                .andExpect(jsonPath("$.data.coachReport.predictedGainRange").isNotEmpty());
    }

    @Test
    void coachReportUsesAiResponseWhenAvailable() throws Exception {
        when(aiClient.growthReport(any(), anyString())).thenReturn(Map.of(
                "headline", "3 份试卷正确率 0.0% → 50.0%，函数已攻克",
                "conqueredHighlights", List.of("函数掌握度 40% → 78%"),
                "persistentRisks", List.of("概率累计错 2 次"),
                "examDayChecklist", List.of("先做 3 道概率变式", "开考先写三查清单"),
                "predictedGainRange", "5–8 分",
                "model", "qwen-plus"));

        // 第一次请求立刻返回确定性评语，AI 评语在后台补
        mockMvc.perform(get("/api/analytics/exam-comparison")
                        .param("subject", "math_high")
                        .header("Authorization", authorization))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.coachReport.model").value("deterministic_rule"));

        String body = "";
        for (int attempt = 0; attempt < 60; attempt++) {
            Thread.sleep(100);
            body = mockMvc.perform(get("/api/analytics/exam-comparison")
                            .param("subject", "math_high")
                            .header("Authorization", authorization))
                    .andReturn().getResponse().getContentAsString();
            if (body.contains("\"model\":\"qwen-plus\"")) {
                break;
            }
        }
        org.junit.jupiter.api.Assertions.assertTrue(body.contains("qwen-plus"), body);

        mockMvc.perform(get("/api/analytics/exam-comparison")
                        .param("subject", "math_high")
                        .header("Authorization", authorization))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.coachPending").value(false))
                .andExpect(jsonPath("$.data.coachReport.model").value("qwen-plus"))
                .andExpect(jsonPath("$.data.coachReport.headline").value(
                        org.hamcrest.Matchers.containsString("函数已攻克")))
                .andExpect(jsonPath("$.data.coachReport.conqueredHighlights[0]").value("函数掌握度 40% → 78%"))
                .andExpect(jsonPath("$.data.coachReport.examDayChecklist.length()").value(2));
    }

    @Test
    void analyticsAreTenantIsolated() throws Exception {
        mockMvc.perform(get("/api/analytics/exam-comparison")
                        .header("Authorization", otherAuthorization))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.examCount").value(0))
                .andExpect(jsonPath("$.data.exams").isEmpty())
                .andExpect(jsonPath("$.data.conqueredKps").isEmpty());

        mockMvc.perform(get("/api/analytics/study-heatmap")
                        .param("days", "7")
                        .header("Authorization", otherAuthorization))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.totalEvents").value(0))
                .andExpect(jsonPath("$.data.activeDays").value(0))
                .andExpect(jsonPath("$.data.currentStreak").value(0));
    }

    private void insertTask(long id, String taskNo, LocalDateTime createdAt) {
        jdbcTemplate.update("""
                INSERT INTO parse_task(id, task_no, trace_id, user_id, file_id, subject, page_range,
                                       status, stage, progress, retry_count, idempotent_key,
                                       pipeline_version, deleted, created_at)
                VALUES (?, ?, ?, 1, 1, 'math_high', '1', 'SUCCEEDED', 'SUCCEEDED', 100, 0, ?, 'v1', 0, ?)
                """, id, taskNo, "tr-" + taskNo, "key-" + taskNo, Timestamp.valueOf(createdAt));
    }

    private void insertHeatmapTask(long id, String taskNo, LocalDateTime createdAt) {
        jdbcTemplate.update("""
                INSERT INTO parse_task(id, task_no, trace_id, user_id, file_id, subject, page_range,
                                       status, stage, progress, retry_count, idempotent_key,
                                       pipeline_version, deleted, created_at)
                VALUES (?, ?, ?, 1, 1, 'math_high', '1', 'FAILED', 'FAILED', 0, 0, ?, 'v1', 0, ?)
                """, id, taskNo, "tr-" + taskNo, "key-" + taskNo, Timestamp.valueOf(createdAt));
    }

    private void insertSnapshot(long id, long taskId, String kpCode, double after) {
        jdbcTemplate.update("""
                INSERT INTO mastery_snapshot(id, user_id, task_id, kp_code, exam_score,
                                             mastery_before, mastery_after, created_at)
                VALUES (?, 1, ?, ?, ?, ?, ?, ?)
                """, id, taskId, kpCode, after, after, after,
                Timestamp.valueOf(LocalDateTime.of(2026, 11, 1, 9, 0).plusDays(taskId * 4)));
    }
}
