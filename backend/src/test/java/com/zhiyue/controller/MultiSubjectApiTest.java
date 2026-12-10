package com.zhiyue.controller;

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

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class MultiSubjectApiTest {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @Autowired
    private JwtService jwtService;

    private String token;

    @BeforeEach
    void setUp() {
        token = jwtService.issue(1L, "alice");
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
                ('PHY-H-MECH-001', 'physics_high', '高中', '牛顿第二定律', '力学', 1.5),
                ('CS408-OS-011', 'cs_408', '大学', '虚拟内存', '操作系统', 1.5)
                """);
        jdbcTemplate.update("""
                INSERT INTO parse_task(id, task_no, trace_id, user_id, file_id, subject, page_range, status, stage,
                                       progress, retry_count, idempotent_key, pipeline_version, deleted)
                VALUES (1, 'T-MS-1', 'tr-ms-1', 1, 1, 'math_high', '1', 'SUCCEEDED', 'SUCCEEDED', 100, 0, 'ms-1', 'v1', 0),
                       (2, 'T-MS-2', 'tr-ms-2', 1, 2, 'physics_high', '1', 'SUCCEEDED', 'SUCCEEDED', 100, 0, 'ms-2', 'v1', 0),
                       (3, 'T-MS-3', 'tr-ms-3', 1, 3, 'cs_408', '1', 'SUCCEEDED', 'SUCCEEDED', 100, 0, 'ms-3', 'v1', 0)
                """);
        jdbcTemplate.update("""
                INSERT INTO question(id, user_id, task_id, page_id, qid, stem, answer_text, mark_type, score, full_score)
                VALUES (1, 1, 1, 1, 'Q1', '数学题', '答案', 'wrong', 0, 6),
                       (2, 1, 2, 1, 'Q1', '物理题', '答案', 'wrong', 0, 6),
                       (3, 1, 3, 1, 'Q1', '408 题', '答案', 'wrong', 0, 6)
                """);
        jdbcTemplate.update("""
                INSERT INTO review_item(user_id, question_id, state, stability, difficulty, due_at, reps, lapses)
                VALUES (1, 1, 'REVIEW', 2, 5, '2026-12-09 08:00:00', 1, 0),
                       (1, 2, 'REVIEW', 2, 5, '2026-12-09 08:10:00', 1, 0),
                       (1, 3, 'REVIEW', 2, 5, '2026-12-09 08:20:00', 1, 0)
                """);
        jdbcTemplate.update("""
                INSERT INTO mastery(user_id, kp_code, score, evidence, evidence_status) VALUES
                (1, 'HS-M-FUNC-001', 0.6, 3.0, 'sufficient'),
                (1, 'PHY-H-MECH-001', 0.45, 3.0, 'sufficient'),
                (1, 'CS408-OS-011', 0.7, 3.0, 'sufficient')
                """);
        jdbcTemplate.update("""
                INSERT INTO mastery_snapshot(user_id, task_id, kp_code, exam_score, mastery_before, mastery_after, created_at) VALUES
                (1, 1, 'HS-M-FUNC-001', 0.6, 0.5, 0.6, '2026-12-09 10:00:00'),
                (1, 2, 'PHY-H-MECH-001', 0.4, 0.5, 0.45, '2026-12-09 11:00:00'),
                (1, 3, 'CS408-OS-011', 0.7, 0.5, 0.7, '2026-12-09 12:00:00')
                """);
    }

    @Test
    void subjectsArePublicAndFilterableByStage() throws Exception {
        mockMvc.perform(get("/api/subjects"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.code").value(0))
                .andExpect(jsonPath("$.data.length()").value(7))
                .andExpect(jsonPath("$.data[0].code").value("math_high"))
                .andExpect(jsonPath("$.data[0].kpCount").value(271))
                .andExpect(jsonPath("$.data[6].code").value("cs_408"))
                .andExpect(jsonPath("$.data[6].stage").value("university"));

        mockMvc.perform(get("/api/subjects").param("stage", "junior"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.length()").value(1))
                .andExpect(jsonPath("$.data[0].code").value("math_junior"));
    }

    @Test
    void tasksCanBeFilteredBySubject() throws Exception {
        mockMvc.perform(get("/api/tasks").param("subject", "physics_high")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.total").value(1))
                .andExpect(jsonPath("$.data.records[0].subject").value("physics_high"));
    }

    @Test
    void masteryOverviewAndTrendCanBeFilteredBySubject() throws Exception {
        mockMvc.perform(get("/api/mastery/overview").param("subject", "physics_high")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.weakTop.length()").value(1))
                .andExpect(jsonPath("$.data.weakTop[0].kpCode").value("PHY-H-MECH-001"));

        mockMvc.perform(get("/api/mastery/trend").param("subject", "cs_408")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.length()").value(1))
                .andExpect(jsonPath("$.data[0].kpCode").value("CS408-OS-011"));
    }

    @Test
    void reviewTodayCanBeFilteredBySubject() throws Exception {
        mockMvc.perform(get("/api/review/today").param("subject", "cs_408")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.length()").value(1))
                .andExpect(jsonPath("$.data[0].qid").value("Q1"))
                .andExpect(jsonPath("$.data[0].stem").value("408 题"));
    }

    @Test
    void invalidSubjectOnCreateIsRejected() throws Exception {
        mockMvc.perform(post("/api/tasks")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"fileId\":999,\"subject\":\"not_enabled\",\"pageRange\":\"1-1\"}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value(400));
    }
}
