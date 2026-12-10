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
import java.util.LinkedHashMap;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class SocraticHistoryAndProfileMatrixTest {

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
        jdbcTemplate.update("DELETE FROM socratic_message");
        jdbcTemplate.update("DELETE FROM study_plan_checkin");
        jdbcTemplate.update("DELETE FROM user_study_note");
        jdbcTemplate.update("DELETE FROM review_item");
        jdbcTemplate.update("DELETE FROM mastery_snapshot");
        jdbcTemplate.update("DELETE FROM mastery");
        jdbcTemplate.update("DELETE FROM question_analysis");
        jdbcTemplate.update("DELETE FROM question_kp");
        jdbcTemplate.update("DELETE FROM question");
        jdbcTemplate.update("DELETE FROM parse_task");
        jdbcTemplate.update("DELETE FROM knowledge_point");

        jdbcTemplate.update("""
                INSERT INTO knowledge_point(code, subject, stage, name, chapter, exam_weight) VALUES
                ('HS-M-FUNC-001', 'math_high', '高中', '函数的概念与表示', '函数', 1.2),
                ('CS408-OS-011', 'cs_408', '大学', '虚拟内存', '操作系统', 1.5)
                """);
        jdbcTemplate.update("""
                INSERT INTO parse_task(id, task_no, trace_id, user_id, file_id, subject, page_range, status, stage,
                                       progress, retry_count, idempotent_key, pipeline_version, deleted)
                VALUES (1, 'T-SOC-MATH', 'tr-soc-math', 1, 1, 'math_high', '1', 'SUCCEEDED', 'SUCCEEDED', 100, 0, 'soc-math', 'v1', 0),
                       (2, 'T-SOC-CS', 'tr-soc-cs', 1, 2, 'cs_408', '1', 'SUCCEEDED', 'SUCCEEDED', 100, 0, 'soc-cs', 'v1', 0)
                """);
        jdbcTemplate.update("""
                INSERT INTO question(id, user_id, task_id, page_id, qid, stem, answer_text, mark_type, score, full_score)
                VALUES (1, 1, 1, 1, 'Q1', '已知函数 f(x)=x^2-4x+3，求单调递减区间。', 'x<2', 'wrong', 0, 6),
                       (2, 1, 2, 1, 'Q1', '说明虚拟内存页表项有效位的作用。', '驻留位', 'wrong', 0, 6)
                """);
        jdbcTemplate.update("""
                INSERT INTO question_kp(user_id, question_id, kp_code, confidence) VALUES
                (1, 1, 'HS-M-FUNC-001', 0.9),
                (1, 2, 'CS408-OS-011', 0.9)
                """);
        jdbcTemplate.update("""
                INSERT INTO question_analysis(user_id, task_id, question_id, error_type, claims_json,
                                              citations_json, root_cause_chain, min_support_sim, is_refused)
                VALUES (1, 1, 1, '概念混淆', '[]', '[]', '[]', 0.8, 0),
                       (1, 2, 2, '计算失误', '[]', '[]', '[]', 0.7, 0)
                """);
        jdbcTemplate.update("""
                INSERT INTO mastery(user_id, kp_code, score, evidence, evidence_status, updated_at) VALUES
                (1, 'HS-M-FUNC-001', 0.600, 3.00, 'sufficient', CURRENT_TIMESTAMP),
                (1, 'CS408-OS-011', 0.450, 3.00, 'sufficient', CURRENT_TIMESTAMP)
                """);
        jdbcTemplate.update("""
                INSERT INTO mastery_snapshot(user_id, task_id, kp_code, exam_score, mastery_before,
                                             mastery_after, created_at) VALUES
                (1, 1, 'HS-M-FUNC-001', 0.6, 0.5, 0.6, '2026-12-09 10:00:00'),
                (1, 2, 'CS408-OS-011', 0.45, 0.5, 0.45, '2026-12-09 11:00:00')
                """);
        jdbcTemplate.update("""
                INSERT INTO review_item(user_id, question_id, state, stability, difficulty, due_at, reps, lapses)
                VALUES (1, 2, 'REVIEW', 2, 5, '2026-12-09 08:00:00', 1, 0)
                """);
    }

    @Test
    void socraticHistoryPersistsAcrossTurnsAndResets() throws Exception {
        JsonNode first = postJson("/api/questions/1/socratic",
                Map.of("step", 1, "userThought", "我先看定义域"));
        assertEquals(1, first.path("data").path("roundCount").asInt());

        mockMvc.perform(get("/api/questions/1/socratic/history")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.messages.length()").value(2))
                .andExpect(jsonPath("$.data.messages[0].role").value("user"))
                .andExpect(jsonPath("$.data.messages[0].content").value("我先看定义域"))
                .andExpect(jsonPath("$.data.messages[1].role").value("assistant"))
                .andExpect(jsonPath("$.data.roundCount").value(1));

        JsonNode second = postJson("/api/questions/1/socratic",
                Map.of("step", 2, "userThought", "端点看起来可取"));
        assertEquals(2, second.path("data").path("roundCount").asInt());
        assertTrue(second.path("data").path("guide").asText().contains("连续对话 2 轮"));

        mockMvc.perform(get("/api/questions/1/socratic/history")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.messages.length()").value(4))
                .andExpect(jsonPath("$.data.roundCount").value(2));

        mockMvc.perform(delete("/api/questions/1/socratic/history")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.deleted").value(4))
                .andExpect(jsonPath("$.data.roundCount").value(0));

        mockMvc.perform(get("/api/questions/1/socratic/history")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.messages.length()").value(0));
    }

    @Test
    void socraticHistoryIsTenantIsolated() throws Exception {
        postJson("/api/questions/1/socratic", Map.of("step", 1, "userThought", "alice 的思路"));
        String otherToken = jwtService.issue(2L, "bob");

        mockMvc.perform(get("/api/questions/1/socratic/history")
                        .header("Authorization", "Bearer " + otherToken))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value(404));

        mockMvc.perform(delete("/api/questions/1/socratic/history")
                        .header("Authorization", "Bearer " + otherToken))
                .andExpect(status().isNotFound());
    }

    @Test
    void checkinUpsertsAndOverviewReturnsPlanAndSubjectMatrix() throws Exception {
        postJson("/api/profile/plan/checkin",
                Map.of("subject", "cs_408", "planDay", 1, "checked", true, "note", "完成先修复盘"));
        JsonNode second = postJson("/api/profile/plan/checkin",
                Map.of("subject", "cs_408", "planDay", 2, "checked", true));
        assertEquals(2, second.path("data").path("completedDays").asInt());
        assertEquals(2, second.path("data").path("streakDays").asInt());

        JsonNode unchecked = postJson("/api/profile/plan/checkin",
                Map.of("subject", "cs_408", "planDay", 4, "checked", false));
        assertEquals(2, unchecked.path("data").path("completedDays").asInt());
        assertEquals(2, unchecked.path("data").path("streakDays").asInt());
        assertEquals(false, unchecked.path("data").path("planCheckins").path("Day 4").asBoolean());

        postJson("/api/profile/plan/checkin",
                Map.of("subject", "cs_408", "planDay", 2, "checked", false));

        mockMvc.perform(get("/api/profile/overview").param("subject", "cs_408")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.planCheckins.length()").value(7))
                .andExpect(jsonPath("$.data.planCheckins['Day 1']").value(true))
                .andExpect(jsonPath("$.data.planCheckins['Day 2']").value(false))
                .andExpect(jsonPath("$.data.completedDays").value(1))
                .andExpect(jsonPath("$.data.streakDays").value(1))
                .andExpect(jsonPath("$.data.subjectMatrix.length()").value(2))
                .andExpect(jsonPath("$.data.subjectMatrix[0].taskCount").value(1))
                .andExpect(jsonPath("$.data.subjectMatrix[0].questionCount").value(1))
                .andExpect(jsonPath("$.data.subjectMatrix[0].wrongCount").value(1))
                .andExpect(jsonPath("$.data.subjectMatrix[0].avgMastery").exists())
                .andExpect(jsonPath("$.data.subjectMatrix[0].dueReviewCount").exists())
                .andExpect(jsonPath("$.data.subjectMatrix[0].topWeakKp").exists());

        String otherToken = jwtService.issue(2L, "bob");
        mockMvc.perform(get("/api/profile/overview")
                        .header("Authorization", "Bearer " + otherToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.completedDays").value(0))
                .andExpect(jsonPath("$.data.subjectMatrix.length()").value(0));
    }

    private JsonNode postJson(String url, Map<String, Object> body) throws Exception {
        String response = mockMvc.perform(post(url)
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(new LinkedHashMap<>(body))))
                .andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString(StandardCharsets.UTF_8);
        return objectMapper.readTree(response);
    }
}
