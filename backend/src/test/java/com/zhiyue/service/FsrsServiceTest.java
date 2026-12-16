package com.zhiyue.service;

import com.zhiyue.common.UserContext;
import com.zhiyue.dto.ReviewItemView;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

import java.time.LocalDateTime;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
@ActiveProfiles("test")
class FsrsServiceTest {

    @Autowired
    private FsrsService fsrsService;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    private long itemId;

    @BeforeEach
    void setUp() {
        UserContext.set(1L, "alice");
        jdbcTemplate.update("DELETE FROM review_item");
        jdbcTemplate.update("DELETE FROM question_kp");
        jdbcTemplate.update("DELETE FROM knowledge_point");
        jdbcTemplate.update("DELETE FROM question");
        jdbcTemplate.update("DELETE FROM parse_task");
        jdbcTemplate.update("DELETE FROM file_record");
        jdbcTemplate.update("INSERT INTO parse_task(id, task_no, user_id, subject, file_id) VALUES (1, 'TSK-T-1', 1, 'math_high', 1)");
        jdbcTemplate.update("INSERT INTO file_record(id, user_id, original_name) VALUES (1, 1, 'test-paper.png')");
        jdbcTemplate.update("INSERT INTO knowledge_point(code, subject, name) VALUES ('KP-T-1', 'math_high', '函数单调性')");
        jdbcTemplate.update("""
                INSERT INTO question(id, user_id, task_id, page_id, qid, stem, answer_text, mark_type)
                VALUES (1, 1, 1, 1, 'Q1', '求单调区间', 'x<2', 'wrong')
                """);
        jdbcTemplate.update("INSERT INTO question_kp(user_id, question_id, kp_code, confidence) VALUES (1, 1, 'KP-T-1', 0.9)");
        jdbcTemplate.update("""
                INSERT INTO review_item(user_id, question_id, state, stability, difficulty, due_at, reps, lapses)
                VALUES (1, 1, 'NEW', 0, 5, ?, 0, 0)
                """, java.sql.Timestamp.valueOf(LocalDateTime.now().minusDays(1)));
        itemId = jdbcTemplate.queryForObject("SELECT id FROM review_item", Long.class);
        jdbcTemplate.update("DELETE FROM question_analysis");
        jdbcTemplate.update("""
                INSERT INTO question_analysis(user_id, task_id, question_id, error_type, claims_json,
                                              citations_json, root_cause_chain, min_support_sim, is_refused)
                VALUES (1, 1, 1, '概念混淆', '[{"claim_id":"c1","text":"先判断对称轴"}',
                        '[{"claim_id":"c1","chunk_codes":["CHK-0002"]}]', '[]', 0.8, 0)
                """);
    }

    @AfterEach
    void tearDown() {
        UserContext.clear();
    }

    @Test
    void easyRatingMovesToReviewWithLongerInterval() {
        ReviewItemView result = fsrsService.rate(itemId, 4);

        assertEquals("REVIEW", result.state());
        assertEquals(1, result.reps());
        assertTrue(result.dueAt().isAfter(LocalDateTime.now()));
        assertEquals(0, result.lapses());
    }

    @Test
    void againRatingEntersRelearningAndCountsLapse() {
        fsrsService.rate(itemId, 4);
        ReviewItemView result = fsrsService.rate(itemId, 1);

        assertEquals("RELEARNING", result.state());
        assertEquals(1, result.lapses());
        assertEquals(2, result.reps());
        // 忘记的题保持今日到期并排到队尾再练
        assertFalse(result.dueAt().isAfter(LocalDateTime.now()));
    }

    @Test
    void twentyEasyRatingsStayBounded() {
        ReviewItemView last = null;
        for (int index = 0; index < 20; index++) {
            last = fsrsService.rate(itemId, 4);
        }

        assertNotNull(last);
        assertEquals(20, last.reps());
        assertTrue(Double.isFinite(last.stability()));
        assertTrue(last.stability() >= 0.5 && last.stability() <= 36500.0);
        assertTrue(Double.isFinite(last.difficulty()));
        assertTrue(last.difficulty() >= 1 && last.difficulty() <= 10);
        assertTrue(last.dueAt().isAfter(LocalDateTime.now().plusDays(30000)));
    }

    @Test
    void twentyAgainRatingsStayBounded() {
        ReviewItemView last = null;
        for (int index = 0; index < 20; index++) {
            last = fsrsService.rate(itemId, 1);
        }

        assertNotNull(last);
        assertEquals(20, last.reps());
        assertEquals(19, last.lapses());
        assertEquals("RELEARNING", last.state());
        assertTrue(Double.isFinite(last.stability()));
        assertTrue(last.stability() >= 0.5 && last.stability() <= 36500.0);
        assertTrue(Double.isFinite(last.difficulty()));
        assertTrue(last.difficulty() >= 1 && last.difficulty() <= 10);
        assertFalse(last.dueAt().isAfter(LocalDateTime.now()));
    }

    @Test
    void todayReturnsDueItems() {
        var today = fsrsService.today();
        assertEquals(1, today.size());
        assertEquals("Q1", today.get(0).qid());
        assertEquals("x<2", today.get(0).studentAnswer());
        assertEquals("概念混淆", today.get(0).errorType());
        assertTrue(today.get(0).explanation().contains("对称轴"));
        assertTrue(today.get(0).citations().contains("CHK-0002"));
        assertEquals("math_high", today.get(0).subject());
        assertEquals("test-paper.png", today.get(0).taskTitle());
        assertEquals("KP-T-1", today.get(0).kpCode());
        assertEquals("函数单调性", today.get(0).kpName());
        ReviewItemView rated = fsrsService.rate(itemId, 4);
        assertEquals("math_high", rated.subject());
        assertEquals("test-paper.png", rated.taskTitle());
        assertEquals("KP-T-1", rated.kpCode());
        assertEquals("函数单调性", rated.kpName());
        assertEquals(0, fsrsService.today().size());
    }
}
