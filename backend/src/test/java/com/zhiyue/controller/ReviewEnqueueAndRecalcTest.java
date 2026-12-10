package com.zhiyue.controller;

import com.zhiyue.common.BizException;
import com.zhiyue.common.UserContext;
import com.zhiyue.dto.ReviewEnqueueResponse;
import com.zhiyue.dto.UpdateQuestionRequest;
import com.zhiyue.security.JwtService;
import com.zhiyue.service.FsrsService;
import com.zhiyue.service.QuestionService;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;

import java.math.BigDecimal;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class ReviewEnqueueAndRecalcTest {

    @Autowired
    private FsrsService fsrsService;

    @Autowired
    private QuestionService questionService;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private JwtService jwtService;

    private long taskId;

    @BeforeEach
    void setUp() {
        UserContext.set(1L, "alice");
        jdbcTemplate.update("DELETE FROM review_item");
        jdbcTemplate.update("DELETE FROM mastery_snapshot");
        jdbcTemplate.update("DELETE FROM mastery");
        jdbcTemplate.update("DELETE FROM question_kp");
        jdbcTemplate.update("DELETE FROM question_analysis");
        jdbcTemplate.update("DELETE FROM question");
        jdbcTemplate.update("DELETE FROM parse_task");
        jdbcTemplate.update("""
                INSERT INTO parse_task
                (task_no, trace_id, user_id, file_id, subject, page_range, status, stage,
                 progress, retry_count, idempotent_key, pipeline_version, deleted)
                VALUES ('T-REV-1', 'tr-rev', 1, 1, 'math_high', '1', 'SUCCEEDED', 'SUCCEEDED',
                        100, 0, 'key-rev', 'v1', 0)
                """);
        taskId = jdbcTemplate.queryForObject("SELECT id FROM parse_task WHERE task_no='T-REV-1'", Long.class);
    }

    @AfterEach
    void tearDown() {
        UserContext.clear();
    }

    private long insertQuestion(String markType, String score, String fullScore) {
        jdbcTemplate.update("""
                INSERT INTO question(user_id, task_id, page_id, qid, stem, answer_text,
                                     mark_type, score, full_score, difficulty)
                VALUES (1, ?, 1, 'Q1', '已知函数 f(x)=x^2-4x+3', 'x=2', ?, ?, ?, 1.00)
                """, taskId, markType, new BigDecimal(score), new BigDecimal(fullScore));
        return jdbcTemplate.queryForObject("SELECT id FROM question WHERE qid='Q1'", Long.class);
    }

    @Test
    void enqueueIsIdempotentAndExposedByHttp() throws Exception {
        long questionId = insertQuestion("wrong", "0", "6");

        ReviewEnqueueResponse first = fsrsService.enqueue(questionId);
        assertTrue(first.added());
        assertEquals(1, first.totalDue());
        assertEquals("NEW", first.reviewItem().state());
        assertEquals(1.0, first.reviewItem().stability(), 0.001);
        assertEquals(5.0, first.reviewItem().difficulty(), 0.001);

        ReviewEnqueueResponse second = fsrsService.enqueue(questionId);
        assertFalse(second.added());
        assertEquals(1, second.totalDue());
        Integer count = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM review_item WHERE user_id=1 AND question_id=?",
                Integer.class, questionId);
        assertEquals(1, count);

        String token = jwtService.issue(1L, "alice");
        mockMvc.perform(post("/api/review/enqueue")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"questionId\":" + questionId + "}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.code").value(0))
                .andExpect(jsonPath("$.data.added").value(false))
                .andExpect(jsonPath("$.data.totalDue").value(1))
                .andExpect(jsonPath("$.data.reviewItem.state").value("NEW"));
    }

    @Test
    void enqueueRejectsOtherUsersQuestion() {
        long questionId = insertQuestion("wrong", "0", "6");
        UserContext.set(2L, "bob");

        BizException error = assertThrows(BizException.class, () -> fsrsService.enqueue(questionId));

        assertEquals(404, error.getCode());
        Integer count = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM review_item WHERE user_id=2", Integer.class);
        assertEquals(0, count);
    }

    @Test
    void markTypeCorrectionRecalculatesMasteryAndWritesSnapshot() {
        long questionId = insertQuestion("wrong", "0", "6");
        jdbcTemplate.update("""
                INSERT INTO question_kp(user_id, question_id, kp_code, confidence)
                VALUES (1, ?, 'HS-M-FUNC-001', 0.9)
                """, questionId);
        jdbcTemplate.update("""
                INSERT INTO mastery(user_id, kp_code, score, evidence, evidence_status, updated_at)
                VALUES (1, 'HS-M-FUNC-001', 0.800, 5.00, 'sufficient', CURRENT_TIMESTAMP)
                """);

        questionService.update(questionId, new UpdateQuestionRequest(null, null, "correct", null));

        Map<String, Object> question = jdbcTemplate.queryForMap(
                "SELECT original_stem, mark_type, score FROM question WHERE id=?", questionId);
        assertEquals("已知函数 f(x)=x^2-4x+3", question.get("original_stem"));
        assertEquals("correct", question.get("mark_type"));
        assertEquals(6.0, ((Number) question.get("score")).doubleValue(), 0.001);

        Map<String, Object> mastery = jdbcTemplate.queryForMap(
                "SELECT score, evidence FROM mastery WHERE user_id=1 AND kp_code='HS-M-FUNC-001'");
        assertEquals(0.86, ((Number) mastery.get("score")).doubleValue(), 0.001);
        assertEquals(6.0, ((Number) mastery.get("evidence")).doubleValue(), 0.01);

        Map<String, Object> snapshot = jdbcTemplate.queryForMap(
                "SELECT * FROM mastery_snapshot WHERE user_id=1 ORDER BY id DESC LIMIT 1");
        assertNotNull(snapshot);
        assertEquals(taskId, ((Number) snapshot.get("task_id")).longValue());
        assertEquals(1.0, ((Number) snapshot.get("exam_score")).doubleValue(), 0.001);
        assertEquals(0.8, ((Number) snapshot.get("mastery_before")).doubleValue(), 0.001);
        assertEquals(0.86, ((Number) snapshot.get("mastery_after")).doubleValue(), 0.001);
    }

    @Test
    void scoreOnlyCorrectionUsesHalfScoreFormula() {
        long questionId = insertQuestion("wrong", "0", "6");
        jdbcTemplate.update("""
                INSERT INTO question_kp(user_id, question_id, kp_code, confidence)
                VALUES (1, ?, 'HS-M-FUNC-001', 0.9)
                """, questionId);

        questionService.update(questionId, new UpdateQuestionRequest(null, null, null, new BigDecimal("3.0")));

        Map<String, Object> mastery = jdbcTemplate.queryForMap(
                "SELECT score, evidence, evidence_status FROM mastery WHERE user_id=1 AND kp_code='HS-M-FUNC-001'");
        double expected = (0.5 * 1.0 + 0.5) / 2.0;
        assertEquals(expected, ((Number) mastery.get("score")).doubleValue(), 0.001);
        assertEquals(1.0, ((Number) mastery.get("evidence")).doubleValue(), 0.01);
        assertEquals("insufficient", mastery.get("evidence_status"));

        Integer snapshots = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM mastery_snapshot WHERE user_id=1", Integer.class);
        assertEquals(1, snapshots);
    }
}
