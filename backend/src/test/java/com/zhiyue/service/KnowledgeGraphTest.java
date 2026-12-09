package com.zhiyue.service;

import com.zhiyue.dto.KpGraph;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

import java.util.Set;
import java.util.stream.Collectors;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

@SpringBootTest
@ActiveProfiles("test")
class KnowledgeGraphTest {

    @Autowired
    private KnowledgeService knowledgeService;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @BeforeEach
    void setUp() {
        jdbcTemplate.update("DELETE FROM kp_dependency");
        jdbcTemplate.update("DELETE FROM knowledge_point");
        for (String code : new String[]{"A", "B", "C", "D", "E"}) {
            jdbcTemplate.update("INSERT INTO knowledge_point(code, subject, name) VALUES (?, 'math_high', ?)",
                    code, "知识点" + code);
        }
        // E -> D -> C -> B -> A
        jdbcTemplate.update("INSERT INTO kp_dependency(prerequisite_id, topic_id, edge_type) VALUES ('D','E','hard')");
        jdbcTemplate.update("INSERT INTO kp_dependency(prerequisite_id, topic_id, edge_type) VALUES ('C','D','hard')");
        jdbcTemplate.update("INSERT INTO kp_dependency(prerequisite_id, topic_id, edge_type) VALUES ('B','C','hard')");
        jdbcTemplate.update("INSERT INTO kp_dependency(prerequisite_id, topic_id, edge_type) VALUES ('A','B','hard')");
    }

    @Test
    void bfsCoversThreeLayersOnly() {
        KpGraph graph = knowledgeService.prerequisites("E", 3);
        Set<String> codes = graph.nodes().stream().map(node -> node.code()).collect(Collectors.toSet());

        assertTrue(codes.contains("E"));
        assertTrue(codes.contains("D"));
        assertTrue(codes.contains("C"));
        assertTrue(codes.contains("B"));
        assertFalse(codes.contains("A"), "第 4 层 A 不应被纳入");
        assertEquals(3, graph.edges().size());
    }

    @Test
    void detailReturnsNode() {
        assertEquals("知识点A", knowledgeService.detail("A").name());
    }
}
