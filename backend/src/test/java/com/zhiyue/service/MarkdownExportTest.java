package com.zhiyue.service;

import com.zhiyue.common.UserContext;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
@ActiveProfiles("test")
class MarkdownExportTest {

    @Autowired
    private ResultService resultService;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @BeforeEach
    void setUp() {
        UserContext.set(1L, "alice");
        jdbcTemplate.update("DELETE FROM variant_question");
        jdbcTemplate.update("DELETE FROM question_analysis");
        jdbcTemplate.update("DELETE FROM question_kp");
        jdbcTemplate.update("DELETE FROM question");
        jdbcTemplate.update("DELETE FROM parse_task");
        jdbcTemplate.update("DELETE FROM kp_chunk");

        jdbcTemplate.update("""
                INSERT INTO parse_task
                (task_no, trace_id, user_id, file_id, subject, page_range, status, stage,
                 progress, retry_count, idempotent_key, pipeline_version, deleted)
                VALUES ('T-MD-1', 'tr-md', 1, 1, 'math_high', '1-2', 'SUCCEEDED', 'SUCCEEDED',
                        100, 0, 'key-md', 'v1', 0)
                """);
        long taskId = jdbcTemplate.queryForObject("SELECT id FROM parse_task WHERE task_no='T-MD-1'", Long.class);
        jdbcTemplate.update("""
                INSERT INTO question(user_id, task_id, page_id, qid, stem, answer_text, mark_type, score, full_score)
                VALUES (1, ?, 1, 'Q1', '已知函数 $f(x)=x^2$', 'x=0', 'wrong', 0, 6)
                """, taskId);
        long questionId = jdbcTemplate.queryForObject("SELECT id FROM question WHERE qid='Q1'", Long.class);
        jdbcTemplate.update("INSERT INTO question_kp(user_id, question_id, kp_code, confidence) VALUES (1, ?, 'HS-M-FUNC-001', 0.9)", questionId);
        jdbcTemplate.update("""
                INSERT INTO question_analysis(user_id, task_id, question_id, error_type, claims_json,
                                              citations_json, root_cause_chain, min_support_sim, is_refused)
                VALUES (1, ?, ?, '概念混淆', '[]', '[{"claim_id":"c1","chunk_codes":["CHK-0001"]}]',
                        '[{"code":"HS-M-FUNC-001"}]', 0.8, 0)
                """, taskId, questionId);
        jdbcTemplate.update("""
                INSERT INTO variant_question(user_id, task_id, question_id, kp_code, difficulty, stem, answer, explanation)
                VALUES (1, ?, ?, 'HS-M-FUNC-001', 1.0, '变式题一', '答案', '解析')
                """, taskId, questionId);
        jdbcTemplate.update("""
                INSERT INTO kp_chunk(chunk_code, kp_code, content, chunk_type)
                VALUES ('CHK-0001', 'HS-M-FUNC-001', '函数是定义域到值域的对应关系。', 'definition')
                """);
    }

    @AfterEach
    void tearDown() {
        UserContext.clear();
    }

    @Test
    void ungradedQuestionExportsWithoutNullScore() {
        long taskId = jdbcTemplate.queryForObject("SELECT id FROM parse_task WHERE task_no='T-MD-1'", Long.class);
        jdbcTemplate.update("UPDATE question SET mark_type='none', score=NULL WHERE task_id=?", taskId);
        String markdown = resultService.exportMarkdown(taskId);
        assertTrue(markdown.contains("- 批改：未批改（未评分）"));
        org.junit.jupiter.api.Assertions.assertFalse(markdown.contains("null/"));
    }

    @Test
    void analysisExposesPersistedModelAndVisionAudit() {
        long taskId = jdbcTemplate.queryForObject("SELECT id FROM parse_task WHERE task_no='T-MD-1'", Long.class);
        jdbcTemplate.update("DELETE FROM analysis_result WHERE task_id=?", taskId);
        jdbcTemplate.update("""
                INSERT INTO analysis_result(user_id,task_id,model,prompt_ver,vlm_trigger_rate)
                VALUES (1,?,'qwen-plus','v2',0.5)
                """, taskId);
        var analysis = resultService.analysis(taskId);
        org.junit.jupiter.api.Assertions.assertEquals("qwen-plus", analysis.get("model"));
        org.junit.jupiter.api.Assertions.assertEquals("v2", analysis.get("promptVer"));
        org.junit.jupiter.api.Assertions.assertEquals(0.5, ((Number) analysis.get("vlmTriggerRate")).doubleValue());
    }

    @Test
    void emptyTaskExportsWithoutNullPointer() {
        jdbcTemplate.update("""
                INSERT INTO parse_task
                (task_no, trace_id, user_id, file_id, subject, page_range, status, stage,
                 progress, retry_count, idempotent_key, pipeline_version, deleted)
                VALUES ('T-MD-EMPTY', 'tr-md-empty', 1, 2, 'math_high', '1', 'SUCCEEDED', 'SUCCEEDED',
                        100, 0, 'key-md-empty', 'v1', 0)
                """);
        long taskId = jdbcTemplate.queryForObject(
                "SELECT id FROM parse_task WHERE task_no='T-MD-EMPTY'", Long.class);

        String markdown = resultService.exportMarkdown(taskId);

        assertTrue(markdown.contains("# 知阅启思 · 研学报告"));
        assertTrue(markdown.contains("## 一、题目与批改"));
        assertTrue(markdown.contains("## 二、变式练习"));
        assertTrue(markdown.contains("## 三、关联知识卡片"));
    }

    @Test
    void markdownContainsAllSections() {
        long taskId = jdbcTemplate.queryForObject("SELECT id FROM parse_task WHERE task_no='T-MD-1'", Long.class);
        String markdown = resultService.exportMarkdown(taskId);

        assertTrue(markdown.contains("# 知阅启思 · 研学报告"));
        assertTrue(markdown.contains("Q1"));
        assertTrue(markdown.contains("概念混淆"));
        assertTrue(markdown.contains("变式 1"));
        assertTrue(markdown.contains("CHK-0001"));
        assertTrue(markdown.contains("## 三、关联知识卡片"));
    }

    @Test
    void correctQuestionExportsWithoutAttribution() {
        long taskId = jdbcTemplate.queryForObject("SELECT id FROM parse_task WHERE task_no='T-MD-1'", Long.class);
        jdbcTemplate.update("""
                INSERT INTO question(user_id, task_id, page_id, qid, stem, answer_text, mark_type, score, full_score)
                VALUES (1, ?, 1, 'Q2', '已知函数 $g(x)=x^3$', 'x=0', 'correct', 6, 6)
                """, taskId);
        long questionId = jdbcTemplate.queryForObject("SELECT id FROM question WHERE qid='Q2'", Long.class);
        // 历史数据/模型仍可能给正确题写错因，导出必须无视它，否则报告会出现「正确 · 归因：方法缺失」
        jdbcTemplate.update("""
                INSERT INTO question_analysis(user_id, task_id, question_id, error_type, claims_json,
                                              citations_json, root_cause_chain, min_support_sim, is_refused)
                VALUES (1, ?, ?, '方法缺失', '[]', '[]', '[]', 0.8, 0)
                """, taskId, questionId);

        String markdown = resultService.exportMarkdown(taskId);

        assertTrue(markdown.contains("### Q2"));
        long attributionCount = markdown.lines().filter(line -> line.startsWith("- 归因：")).count();
        org.junit.jupiter.api.Assertions.assertEquals(1, attributionCount);

        // 接口读时同样收敛：正确题的 errorType 必须为空，错题保留原错因
        @SuppressWarnings("unchecked")
        java.util.List<com.zhiyue.entity.QuestionAnalysis> items =
                (java.util.List<com.zhiyue.entity.QuestionAnalysis>) resultService.analysis(taskId).get("items");
        long q1Id = jdbcTemplate.queryForObject("SELECT id FROM question WHERE qid='Q1'", Long.class);
        java.util.List<String> q1Types = items.stream().filter(item -> item.getQuestionId() == q1Id)
                .map(com.zhiyue.entity.QuestionAnalysis::getErrorType).toList();
        java.util.List<String> q2Types = items.stream().filter(item -> item.getQuestionId() == questionId)
                .map(com.zhiyue.entity.QuestionAnalysis::getErrorType).toList();
        org.junit.jupiter.api.Assertions.assertEquals(java.util.List.of("概念混淆"), q1Types);
        org.junit.jupiter.api.Assertions.assertEquals(1, q2Types.size());
        org.junit.jupiter.api.Assertions.assertNull(q2Types.get(0));
    }
}
