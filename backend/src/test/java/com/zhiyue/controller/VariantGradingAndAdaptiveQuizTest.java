package com.zhiyue.controller;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.zhiyue.security.JwtService;
import com.zhiyue.service.AiClient;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;

import java.nio.charset.StandardCharsets;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class VariantGradingAndAdaptiveQuizTest {

    private static final String KP = "HS-M-FUNC-001";
    private static final String REFERENCE = "对称轴 x=3，开口向上，单调递减区间为 (-∞,3)";

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @Autowired
    private JwtService jwtService;

    @Autowired
    private ObjectMapper objectMapper;

    @MockBean
    private AiClient aiClient;

    private String token;

    @BeforeEach
    void setUp() {
        token = jwtService.issue(1L, "alice");
        jdbcTemplate.update("DELETE FROM review_item");
        jdbcTemplate.update("DELETE FROM mastery_snapshot");
        jdbcTemplate.update("DELETE FROM mastery");
        jdbcTemplate.update("DELETE FROM question_analysis");
        jdbcTemplate.update("DELETE FROM question_kp");
        jdbcTemplate.update("DELETE FROM variant_question");
        jdbcTemplate.update("DELETE FROM question");
        jdbcTemplate.update("DELETE FROM parse_task");
        jdbcTemplate.update("DELETE FROM knowledge_point");

        jdbcTemplate.update("""
                INSERT INTO knowledge_point(code, subject, stage, name, chapter, exam_weight) VALUES
                ('HS-M-FUNC-001', 'math_high', '高中', '函数的概念与表示', '函数', 1.2)
                """);
        jdbcTemplate.update("""
                INSERT INTO parse_task(id, task_no, trace_id, user_id, file_id, subject, page_range, status, stage,
                                       progress, retry_count, idempotent_key, pipeline_version, deleted)
                VALUES (1, 'T-GRADE-1', 'tr-grade-1', 1, 1, 'math_high', '1', 'SUCCEEDED', 'SUCCEEDED', 100, 0, 'grade-1', 'v1', 0)
                """);
        jdbcTemplate.update("""
                INSERT INTO question(id, user_id, task_id, page_id, qid, stem, answer_text, mark_type, score, full_score)
                VALUES (1, 1, 1, 1, 'Q1', '求 f(x)=x^2-6x+5 的单调递减区间。', '(-∞,3)', 'wrong', 0, 6)
                """);
        jdbcTemplate.update("""
                INSERT INTO question_kp(user_id, question_id, kp_code, confidence)
                VALUES (1, 1, 'HS-M-FUNC-001', 0.9)
                """);
        jdbcTemplate.update("""
                INSERT INTO question_analysis(user_id, task_id, question_id, error_type, claims_json,
                                              citations_json, root_cause_chain, min_support_sim, is_refused)
                VALUES (1, 1, 1, '概念混淆', '[]', '[]', '[]', 0.8, 0)
                """);
        jdbcTemplate.update("""
                INSERT INTO mastery(user_id, kp_code, score, evidence, evidence_status, updated_at)
                VALUES (1, 'HS-M-FUNC-001', 0.800, 3.00, 'sufficient', CURRENT_TIMESTAMP)
                """);
        jdbcTemplate.update("""
                INSERT INTO variant_question(id, user_id, task_id, question_id, kp_code, difficulty,
                                             stem, answer, explanation) VALUES
                (1, 1, 1, 1, 'HS-M-FUNC-001', 1.0,
                 '求 f(x)=x^2-6x+5 的单调递减区间。', ?, '二次函数开口向上，对称轴左侧递减。'),
                (2, 1, 1, 1, 'HS-M-FUNC-001', 1.2,
                 '求 f(x)=x^2-8x+12 的单调递减区间。', '(-∞,4)', '对称轴 x=4，开口向上。')
                """, REFERENCE);
    }

    @Test
    void aiGradingUpdatesMasteryWithContinuousScore() throws Exception {
        when(aiClient.gradeVariant(any(), any())).thenReturn(Map.of(
                "score", 85,
                "verdict", "correct",
                "isCorrect", true,
                "errorStep", "",
                "feedback", "对称轴与区间结论正确。",
                "improvementTip", "补充端点取舍。",
                "model", "qwen-plus"));

        mockMvc.perform(post("/api/variants/1/practice")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"userAnswer\":\"对称轴 x=3，开口向上，(-∞,3)\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.score").value(85))
                .andExpect(jsonPath("$.data.verdict").value("correct"))
                .andExpect(jsonPath("$.data.isCorrect").value(true))
                .andExpect(jsonPath("$.data.feedback").isNotEmpty())
                .andExpect(jsonPath("$.data.autoEnqueuedReview").value(false))
                .andExpect(jsonPath("$.data.masteryBefore").value(0.8))
                .andExpect(jsonPath("$.data.masteryAfter").value(0.813));

        Integer snapshots = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM mastery_snapshot WHERE user_id=1 AND kp_code=?", Integer.class, KP);
        assertEquals(1, snapshots);
        Integer reviews = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM review_item WHERE user_id=1", Integer.class);
        assertEquals(0, reviews);
    }

    @Test
    void wrongGradingAutoEnqueuesReviewIdempotently() throws Exception {
        when(aiClient.gradeVariant(any(), any())).thenReturn(Map.of(
                "score", 30,
                "verdict", "wrong",
                "isCorrect", false,
                "errorStep", "对称轴计算错误",
                "feedback", "对称轴应为 x=3。",
                "improvementTip", "先求对称轴再判断单调区间。",
                "model", "qwen-plus"));

        mockMvc.perform(post("/api/variants/1/practice")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"userAnswer\":\"x=4\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.verdict").value("wrong"))
                .andExpect(jsonPath("$.data.autoEnqueuedReview").value(true))
                .andExpect(jsonPath("$.data.masteryAfter").value(0.675));

        mockMvc.perform(post("/api/variants/1/practice")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"userAnswer\":\"x=4\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.autoEnqueuedReview").value(false));

        Integer reviews = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM review_item WHERE user_id=1 AND question_id=1", Integer.class);
        assertEquals(1, reviews);
    }

    @Test
    void localFallbackGradesWhenAiUnavailable() throws Exception {
        when(aiClient.gradeVariant(any(), any())).thenReturn(null);

        mockMvc.perform(post("/api/variants/1/practice")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"userAnswer\":\"对称轴 x=3，开口向上，单调递减区间为 (-∞,3)\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.score").value(org.hamcrest.Matchers.greaterThanOrEqualTo(80)))
                .andExpect(jsonPath("$.data.verdict").value("correct"));
    }

    @Test
    void legacyResultModeStillWorks() throws Exception {
        mockMvc.perform(post("/api/variants/1/practice")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"result\":\"correct\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.result").value("correct"))
                .andExpect(jsonPath("$.data.score").value(100))
                .andExpect(jsonPath("$.data.masteryBefore").value(0.8))
                .andExpect(jsonPath("$.data.masteryAfter").value(0.85));
    }

    @Test
    void adaptiveQuizAssemblesFromWeakTargetsAndIsTenantIsolated() throws Exception {
        String response = mockMvc.perform(post("/api/quiz/adaptive/generate")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"subject\":\"math_high\",\"count\":3}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.quizId").isNotEmpty())
                .andExpect(jsonPath("$.data.totalCount").value(3))
                .andExpect(jsonPath("$.data.estimatedMinutes").value(9))
                .andExpect(jsonPath("$.data.focusKps[0]").value(KP))
                .andExpect(jsonPath("$.data.items[0].itemType").value("variant"))
                .andExpect(jsonPath("$.data.items[0].referenceAnswer").isNotEmpty())
                .andExpect(jsonPath("$.data.items[0].leverageReason").isNotEmpty())
                .andReturn().getResponse().getContentAsString(StandardCharsets.UTF_8);
        JsonNode items = objectMapper.readTree(response).path("data").path("items");
        assertTrue(items.size() == 3);
        JsonNode original = items.get(2);
        assertEquals("question", original.path("itemType").asText());
        assertTrue(original.path("referenceAnswer").isNull());
        assertEquals(false, original.path("referenceAnswerAvailable").asBoolean());
        assertEquals("(-∞,3)", original.path("studentAnswer").asText());
        assertTrue(items.get(0).path("referenceAnswerAvailable").asBoolean());

        String otherToken = jwtService.issue(2L, "bob");
        mockMvc.perform(post("/api/quiz/adaptive/generate")
                        .header("Authorization", "Bearer " + otherToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"subject\":\"math_high\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.totalCount").value(0));
    }
}
