package com.zhiyue.controller;

import com.zhiyue.security.JwtService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class TaskFieldAndPreviewTest {

    private static final byte[] PNG_BYTES = new byte[]{(byte) 0x89, 'P', 'N', 'G', 1, 2, 3, 4};

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @Autowired
    private JwtService jwtService;

    @Value("${app.storage.root}")
    private String storageRoot;

    private String tokenA;
    private String tokenB;
    private long taskId;

    @BeforeEach
    void setUp() throws Exception {
        for (String table : new String[]{"doc_page", "question", "parse_task", "file_record"}) {
            jdbcTemplate.update("DELETE FROM " + table);
        }
        Path root = Paths.get(storageRoot);
        Files.createDirectories(root.resolve("demo"));
        Files.write(root.resolve("demo/preview.png"), PNG_BYTES);

        jdbcTemplate.update("""
                INSERT INTO file_record(user_id, original_name, storage_path, sha256)
                VALUES (1, '演示试卷.png', 'demo/preview.png', 'sha-preview')
                """);
        long fileId = jdbcTemplate.queryForObject("SELECT id FROM file_record", Long.class);

        jdbcTemplate.update("""
                INSERT INTO parse_task(task_no, trace_id, user_id, file_id, subject, page_range, status, stage,
                                       progress, retry_count, idempotent_key, pipeline_version, deleted)
                VALUES ('T-F-1', 'tr-f', 1, ?, 'math_high', '1-1', 'SUCCEEDED', 'SUCCEEDED', 100, 0, 'key-f', 'v1', 0)
                """, fileId);
        taskId = jdbcTemplate.queryForObject("SELECT id FROM parse_task WHERE task_no='T-F-1'", Long.class);

        jdbcTemplate.update("""
                INSERT INTO doc_page(user_id, task_id, page_no, raw_image_path, processed_image_path, layout_type)
                VALUES (1, ?, 1, 'demo/preview.png', 'demo/preview.png', 'single_column')
                """, taskId);
        jdbcTemplate.update("""
                INSERT INTO question(user_id, task_id, page_id, qid, stem, mark_type, score, full_score)
                VALUES (1, ?, 1, 'Q1', '题一', 'wrong', 0, 6), (1, ?, 1, 'Q2', '题二', 'correct', 6, 6)
                """, taskId, taskId);

        tokenA = jwtService.issue(1L, "alice");
        tokenB = jwtService.issue(2L, "bob");
    }

    @Test
    void taskDetailCarriesFileNameAndCounts() throws Exception {
        mockMvc.perform(get("/api/tasks/" + taskId).header("Authorization", "Bearer " + tokenA))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.fileName").value("演示试卷.png"))
                .andExpect(jsonPath("$.data.questionCount").value(2))
                .andExpect(jsonPath("$.data.wrongCount").value(1));

        mockMvc.perform(get("/api/tasks").header("Authorization", "Bearer " + tokenA))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.records[0].questionCount").value(2))
                .andExpect(jsonPath("$.data.records[0].wrongCount").value(1));
    }

    @Test
    void previewServesImageForOwnerOnly() throws Exception {
        var response = mockMvc.perform(get("/api/tasks/" + taskId + "/pages/1/image?type=raw")
                        .header("Authorization", "Bearer " + tokenA))
                .andExpect(status().isOk())
                .andExpect(content().contentType("image/png"))
                .andReturn();
        assertArrayEquals(PNG_BYTES, response.getResponse().getContentAsByteArray());

        mockMvc.perform(get("/api/tasks/" + taskId + "/pages/1/image?type=raw")
                        .header("Authorization", "Bearer " + tokenB))
                .andExpect(status().isNotFound());
    }

    @Test
    void pathTraversalIsRejected() throws Exception {
        jdbcTemplate.update("UPDATE doc_page SET raw_image_path='../../secret.png' WHERE task_id=?", taskId);

        mockMvc.perform(get("/api/tasks/" + taskId + "/pages/1/image?type=raw")
                        .header("Authorization", "Bearer " + tokenA))
                .andExpect(status().isForbidden());
    }
}
