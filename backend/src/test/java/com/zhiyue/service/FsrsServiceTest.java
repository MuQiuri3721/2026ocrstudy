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
        jdbcTemplate.update("""
                INSERT INTO review_item(user_id, question_id, state, stability, difficulty, due_at, reps, lapses)
                VALUES (1, 1, 'NEW', 0, 5, ?, 0, 0)
                """, java.sql.Timestamp.valueOf(LocalDateTime.now().minusDays(1)));
        itemId = jdbcTemplate.queryForObject("SELECT id FROM review_item", Long.class);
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
    }

    @Test
    void todayReturnsDueItems() {
        assertEquals(1, fsrsService.today().size());
        fsrsService.rate(itemId, 4);
        assertEquals(0, fsrsService.today().size());
    }
}
