package com.zhiyue.service;

import com.zhiyue.common.BizException;
import com.zhiyue.common.UserContext;
import com.zhiyue.controller.QuestionController;
import com.zhiyue.dto.LoginRequest;
import com.zhiyue.dto.UpdateQuestionRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

import java.math.BigDecimal;
import java.time.LocalDateTime;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
@ActiveProfiles("test")
class AuditRound3BackendTest {

    @Autowired
    private AuthService authService;

    @Autowired
    private VerificationCodeStore codeStore;

    @Autowired
    private TaskResultService taskResultService;

    @Autowired
    private QuestionService questionService;

    @Autowired
    private LearnerProfileService profileService;

    @Autowired
    private PredictionService predictionService;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @BeforeEach
    void setUp() {
        UserContext.set(1L, "alice");
        codeStore.delete("login:fail:case_user");
    }

    @AfterEach
    void tearDown() {
        UserContext.clear();
    }

    @Test
    void loginLockoutIsCaseInsensitive() {
        String[] variants = {"case_user", "Case_User", "CASE_USER", "cAsE_uSeR"};
        for (String v : variants) {
            BizException ex = assertThrows(BizException.class,
                    () -> authService.login(new LoginRequest(v, "wrong_pass_1")));
            assertEquals(401, ex.getCode());
        }
        BizException locked = assertThrows(BizException.class,
                () -> authService.login(new LoginRequest("Case_user", "wrong_pass_5")));
        assertEquals(429, locked.getCode());
    }

    @Test
    void terminalFailedTaskCannotBeOverwrittenBySucceededAndProgressUpdatesApply() {
        jdbcTemplate.update("DELETE FROM task_dead_letter");
        jdbcTemplate.update("DELETE FROM parse_task WHERE task_no IN ('TSK-R3-1', 'TSK-R3-2')");
        jdbcTemplate.update("""
                INSERT INTO parse_task(id, task_no, user_id, subject, status, stage, progress, retry_count, deleted)
                VALUES (901, 'TSK-R3-1', 1, 'math_high', 'FAILED', 'FAILED', 20, 0, 0),
                       (902, 'TSK-R3-2', 1, 'math_high', 'PARSING', 'PARSING', 25, 0, 0)
                """);

        var blocked = taskResultService.apply("TSK-R3-1", 0, "SUCCEEDED", "SUCCEEDED", 100, null, null, "tr-1");
        assertEquals(false, blocked.get("applied"));
        assertEquals("FAILED", jdbcTemplate.queryForObject(
                "SELECT status FROM parse_task WHERE id = 901", String.class));

        var progressed = taskResultService.apply("TSK-R3-2", 0, "PARSING", "PARSING", 60, null, null, "tr-2");
        assertEquals(true, progressed.get("applied"));
        assertEquals(60, jdbcTemplate.queryForObject(
                "SELECT progress FROM parse_task WHERE id = 902", Integer.class));
    }

    @Test
    void correctingQuestionDeletesStaleReviewItem() {
        jdbcTemplate.update("DELETE FROM review_item");
        jdbcTemplate.update("DELETE FROM question WHERE id = 903");
        jdbcTemplate.update("DELETE FROM parse_task WHERE id = 903");
        jdbcTemplate.update("INSERT INTO parse_task(id, task_no, user_id, subject, deleted) VALUES (903, 'TSK-R3-3', 1, 'math_high', 0)");
        jdbcTemplate.update("""
                INSERT INTO question(id, user_id, task_id, page_id, qid, stem, mark_type, full_score, score)
                VALUES (903, 1, 903, 1, 'Q1', 'stem', 'wrong', 10.0, 0.0)
                """);
        jdbcTemplate.update("""
                INSERT INTO review_item(user_id, question_id, state, stability, difficulty, due_at, reps, lapses)
                VALUES (1, 903, 'NEW', 1.0, 5.0, ?, 0, 0)
                """, java.sql.Timestamp.valueOf(LocalDateTime.now()));

        questionService.update(903L, new UpdateQuestionRequest(null, null, "correct", new BigDecimal("10.0")));
        Integer remaining = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM review_item WHERE question_id = 903", Integer.class);
        assertEquals(0, remaining);
    }

    @Test
    void uncheckingAllPreservesSubjectCheckinNotesWhenNoteIsNull() {
        jdbcTemplate.update("DELETE FROM study_plan_checkin");
        profileService.checkin("math_high", 2, true, "重点刷导数");
        profileService.checkin("all", 2, false, null);
        String savedNote = jdbcTemplate.queryForObject(
                "SELECT note FROM study_plan_checkin WHERE subject = 'math_high' AND plan_day = 2",
                String.class);
        assertEquals("重点刷导数", savedNote);
    }

    @Test
    void predictionWhatIfExcludesTargetSelfOnCycle() {
        jdbcTemplate.update("DELETE FROM kp_dependency WHERE topic_id IN ('KP-CYC-A', 'KP-CYC-B')");
        jdbcTemplate.update("DELETE FROM knowledge_point WHERE code IN ('KP-CYC-A', 'KP-CYC-B')");
        jdbcTemplate.update("INSERT INTO knowledge_point(code, subject, name) VALUES ('KP-CYC-A', 'math_high', 'A'), ('KP-CYC-B', 'math_high', 'B')");
        jdbcTemplate.update("INSERT INTO kp_dependency(topic_id, prerequisite_id) VALUES ('KP-CYC-A', 'KP-CYC-B'), ('KP-CYC-B', 'KP-CYC-A')");

        var whatIf = predictionService.whatIf("KP-CYC-A");
        assertTrue(whatIf.steps().stream().noneMatch(s -> "KP-CYC-A".equals(s.kpCode())));
        assertFalse(whatIf.steps().isEmpty());
    }
}
