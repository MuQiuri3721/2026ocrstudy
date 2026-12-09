package com.zhiyue.service;

import com.zhiyue.common.UserContext;
import com.zhiyue.dto.MasteryOverview;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

@SpringBootTest
@ActiveProfiles("test")
class MasteryOverviewTest {

    @Autowired
    private MasteryService masteryService;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @BeforeEach
    void setUp() {
        UserContext.set(1L, "alice");
        jdbcTemplate.update("DELETE FROM mastery");
        jdbcTemplate.update("DELETE FROM question_analysis");
        jdbcTemplate.update("DELETE FROM knowledge_point");
        jdbcTemplate.update("""
                INSERT INTO knowledge_point(code, subject, name, chapter, exam_weight)
                VALUES ('KP-1', 'math_high', '函数的单调性', '函数', 1.4)
                """);
        jdbcTemplate.update("""
                INSERT INTO mastery(user_id, kp_code, score, evidence, evidence_status)
                VALUES (1, 'KP-1', 0.4, 3.0, 'sufficient')
                """);
        jdbcTemplate.update("""
                INSERT INTO question_analysis(user_id, task_id, question_id, error_type, claims_json,
                                              citations_json, min_support_sim, is_refused)
                VALUES (1, 1, 1, '概念混淆', '[]', '[]', 0.8, 0)
                """);
    }

    @AfterEach
    void tearDown() {
        UserContext.clear();
    }

    @Test
    void weakPointCarriesWeightAndChapter() {
        MasteryOverview overview = masteryService.overview();

        assertEquals(1, overview.distribution().stream().mapToLong(MasteryOverview.Bucket::count).sum());
        assertEquals(1, overview.weakTop().size());
        MasteryOverview.WeakPoint weak = overview.weakTop().get(0);
        assertEquals("函数的单调性", weak.name());
        assertEquals(1.4, weak.examWeight(), 0.0001);
        assertEquals("函数", weak.chapter());
        assertEquals(0.84, weak.priority(), 0.0001);
        assertNotNull(overview.errorTypes());
    }
}
