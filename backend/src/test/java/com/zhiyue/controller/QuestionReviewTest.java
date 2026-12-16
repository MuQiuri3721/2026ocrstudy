package com.zhiyue.controller;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.zhiyue.security.JwtService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;

import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class QuestionReviewTest {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private ObjectMapper objectMapper;

    @Autowired
    private JwtService jwtService;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    private String token;
    private long questionId;
    private long taskId;

    @BeforeEach
    void setUp() {
        jdbcTemplate.update("DELETE FROM question");
        jdbcTemplate.update("DELETE FROM parse_task");
        jdbcTemplate.update("""
                INSERT INTO parse_task
                (task_no, trace_id, user_id, file_id, subject, page_range, status, stage,
                 progress, retry_count, idempotent_key, pipeline_version, deleted)
                VALUES ('T-Q-1', 'tr-q', 1, 1, 'math_high', '1-2', 'SUCCEEDED', 'SUCCEEDED',
                        100, 0, 'key-q', 'v1', 0)
                """);
        taskId = jdbcTemplate.queryForObject("SELECT id FROM parse_task WHERE task_no='T-Q-1'", Long.class);
        jdbcTemplate.update("""
                INSERT INTO question
                (user_id, task_id, page_id, qid, stem, original_stem, answer_text, original_answer,
                 mark_type, score, full_score, ocr_confidence, is_reviewed, needs_review,
                 vlm_candidate_stem, vlm_candidate_answer, review_reason, vlm_edit_ratio)
                VALUES (1, ?, 1, 'Q1', '原题干', '原题干', '原答案', '原答案',
                        'wrong', 0, 6, 0.580, 0, 1,
                        'VLM 题干 $x^2$', 'VLM 答案 $x=2$', 'vlm_conflict', 0.615)
                """, taskId);
        questionId = jdbcTemplate.queryForObject("SELECT id FROM question WHERE qid='Q1'", Long.class);
        token = jwtService.issue(1L, "alice");
    }

    @Test
    void reviewPreservesOriginalText() throws Exception {
        String body = objectMapper.writeValueAsString(Map.of("stem", "改后题干", "answerText", "改后答案"));

        mockMvc.perform(patch("/api/questions/" + questionId)
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(body))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.stem").value("改后题干"))
                .andExpect(jsonPath("$.data.originalStem").value("原题干"))
                .andExpect(jsonPath("$.data.originalAnswer").value("原答案"))
                .andExpect(jsonPath("$.data.isReviewed").value(1));

        Map<String, Object> row = jdbcTemplate.queryForMap(
                "SELECT stem, original_stem FROM question WHERE id=?", questionId);
        assertEquals("改后题干", row.get("stem"));
        assertEquals("原题干", row.get("original_stem"));
    }

    @Test
    void secondEditKeepsFirstOriginal() throws Exception {
        String first = objectMapper.writeValueAsString(Map.of("stem", "第一次修改"));
        String second = objectMapper.writeValueAsString(Map.of("stem", "第二次修改"));

        mockMvc.perform(patch("/api/questions/" + questionId).header("Authorization", "Bearer " + token)
                .contentType(MediaType.APPLICATION_JSON).content(first)).andExpect(status().isOk());
        mockMvc.perform(patch("/api/questions/" + questionId).header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON).content(second))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.stem").value("第二次修改"))
                .andExpect(jsonPath("$.data.originalStem").value("原题干"));
    }

    @Test
    void markingQuestionUngradedClearsScore() throws Exception {
        String body = objectMapper.writeValueAsString(Map.of("markType", "none"));

        mockMvc.perform(patch("/api/questions/" + questionId)
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(body))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.markType").value("none"));

        Object score = jdbcTemplate.queryForObject("SELECT score FROM question WHERE id=?", Object.class, questionId);
        org.junit.jupiter.api.Assertions.assertNull(score);
    }

    @Test
    void questionListIsScopedToOwner() throws Exception {
        mockMvc.perform(get("/api/tasks/" + taskId + "/questions").header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.length()").value(1))
                .andExpect(jsonPath("$.data[0].qid").value("Q1"))
                .andExpect(jsonPath("$.data[0].needsReview").value(1))
                .andExpect(jsonPath("$.data[0].reviewReason").value("vlm_conflict"))
                .andExpect(jsonPath("$.data[0].vlmCandidateStem").value("VLM 题干 $x^2$"))
                .andExpect(jsonPath("$.data[0].vlmCandidateAnswer").value("VLM 答案 $x=2$"))
                .andExpect(jsonPath("$.data[0].vlmEditRatio").value(0.615));

        String intruder = jwtService.issue(999L, "intruder");
        mockMvc.perform(get("/api/tasks/" + taskId + "/questions").header("Authorization", "Bearer " + intruder))
                .andExpect(status().isNotFound());
    }
}
