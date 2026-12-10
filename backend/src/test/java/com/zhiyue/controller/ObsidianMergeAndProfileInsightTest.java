package com.zhiyue.controller;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.zhiyue.security.JwtService;
import com.zhiyue.service.AiClient;
import com.zhiyue.service.ObsidianVaultService;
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

import java.util.LinkedHashMap;
import java.util.Map;

import static org.hamcrest.Matchers.containsString;
import static org.hamcrest.Matchers.greaterThan;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class ObsidianMergeAndProfileInsightTest {

    private static final String EXISTING = """
            # 卡片

            ## 正文
            旧内容

            <!-- zhiyue:user-notes-start -->
            ## 我的批注
            - 第一条手写笔记
            - 公式 $x^2$ 与 [[双链]]
            <!-- zhiyue:user-notes-end -->
            """;

    private static final String FRESH = """
            # 卡片

            ## 正文
            新内容

            <!-- zhiyue:user-notes-start -->
            ## 我的复盘批注（增量同步保留区）

            <!-- zhiyue:user-notes-end -->
            """;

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
                VALUES (1, 'T-INS-MATH', 'tr-ins-math', 1, 1, 'math_high', '1', 'SUCCEEDED', 'SUCCEEDED', 100, 0, 'ins-math', 'v1', 0),
                       (2, 'T-INS-CS', 'tr-ins-cs', 1, 2, 'cs_408', '1', 'SUCCEEDED', 'SUCCEEDED', 100, 0, 'ins-cs', 'v1', 0)
                """);
        jdbcTemplate.update("""
                INSERT INTO question(id, user_id, task_id, page_id, qid, stem, mark_type, score, full_score)
                VALUES (1, 1, 1, 1, 'Q1', '数学题', 'wrong', 0, 6),
                       (2, 1, 2, 1, 'Q1', '408 题', 'wrong', 0, 6)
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
                (1, 2, 'CS408-OS-011', 0.4, 0.5, 0.45, '2026-12-09 11:00:00')
                """);
    }

    @Test
    void mergePreservesUserNotesAcrossRepeatedSync() {
        String merged = ObsidianVaultService.mergePreservingUserNotes(EXISTING, FRESH);

        assertTrue(merged.contains("## 我的批注\n- 第一条手写笔记\n- 公式 $x^2$ 与 [[双链]]\n"));
        assertTrue(merged.contains("新内容"));
        assertFalse(merged.contains("旧内容"), "新生成正文应覆盖旧正文");
        assertTrue(merged.contains(ObsidianVaultService.USER_NOTES_START));
        assertTrue(merged.contains(ObsidianVaultService.USER_NOTES_END));

        String mergedAgain = ObsidianVaultService.mergePreservingUserNotes(merged, FRESH);
        assertEquals(merged, mergedAgain, "重复同步必须幂等，用户批注零丢失");
        assertEquals(1, countOccurrences(mergedAgain, ObsidianVaultService.USER_NOTES_START));
        assertEquals(1, countOccurrences(mergedAgain, ObsidianVaultService.USER_NOTES_END));
    }

    @Test
    void mergeAppendsPreservedNotesWhenFreshHasNoMarkers() {
        String merged = ObsidianVaultService.mergePreservingUserNotes(EXISTING, "# 卡片\n\n新内容\n");

        assertTrue(merged.contains("新内容"));
        assertTrue(merged.contains("第一条手写笔记"));
        assertTrue(merged.endsWith("\n"));
        assertTrue(ObsidianVaultService.hasUserNotes(merged));
    }

    @Test
    void mergeEndpointReturnsMergedContent() throws Exception {
        Map<String, String> body = new LinkedHashMap<>();
        body.put("existingContent", EXISTING);
        body.put("freshContent", FRESH);

        mockMvc.perform(post("/api/export/obsidian/merge")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(body)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.code").value(0))
                .andExpect(jsonPath("$.data.preservedUserNotes").value(true))
                .andExpect(jsonPath("$.data.bytes").value(greaterThan(0)))
                .andExpect(jsonPath("$.data.mergedContent").value(containsString("第一条手写笔记")))
                .andExpect(jsonPath("$.data.mergedContent").value(containsString("新内容")));

        mockMvc.perform(post("/api/export/obsidian/merge")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value(400));
    }

    @Test
    void profileOverviewFallsBackToDeterministicInsight() throws Exception {
        mockMvc.perform(get("/api/profile/overview").param("subject", "cs_408")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.dimensions.length()").value(5))
                .andExpect(jsonPath("$.data.insight.insights.length()").value(3))
                .andExpect(jsonPath("$.data.insight.insights[0].evidence").isNotEmpty())
                .andExpect(jsonPath("$.data.insight.motto").isNotEmpty())
                .andExpect(jsonPath("$.data.insight.reviewRhythm").isNotEmpty())
                .andExpect(jsonPath("$.data.insight.model").value("local_deterministic"))
                .andExpect(jsonPath("$.data.insight.subject").value("cs_408"));
    }

    private int countOccurrences(String text, String needle) {
        int count = 0;
        int index = 0;
        while ((index = text.indexOf(needle, index)) >= 0) {
            count++;
            index += needle.length();
        }
        return count;
    }
}
