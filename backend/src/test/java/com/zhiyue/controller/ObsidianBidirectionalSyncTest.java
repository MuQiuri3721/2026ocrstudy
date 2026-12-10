package com.zhiyue.controller;

import com.fasterxml.jackson.databind.JsonNode;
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

import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import static org.hamcrest.Matchers.greaterThan;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class ObsidianBidirectionalSyncTest {

    private static final String CS_KP = "CS408-OS-011";
    private static final String CS_PREREQ = "CS408-DS-001";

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
        jdbcTemplate.update("DELETE FROM user_study_note");
        jdbcTemplate.update("DELETE FROM review_item");
        jdbcTemplate.update("DELETE FROM mastery_snapshot");
        jdbcTemplate.update("DELETE FROM mastery");
        jdbcTemplate.update("DELETE FROM variant_question");
        jdbcTemplate.update("DELETE FROM question_analysis");
        jdbcTemplate.update("DELETE FROM question_kp");
        jdbcTemplate.update("DELETE FROM question");
        jdbcTemplate.update("DELETE FROM parse_task");
        jdbcTemplate.update("DELETE FROM kp_dependency");
        jdbcTemplate.update("DELETE FROM kp_chunk");
        jdbcTemplate.update("DELETE FROM knowledge_point");

        jdbcTemplate.update("""
                INSERT INTO knowledge_point(code, subject, stage, name, chapter, exam_weight) VALUES
                ('HS-M-FUNC-001', 'math_high', '高中', '函数的概念与表示', '函数', 1.2),
                ('CS408-OS-011', 'cs_408', '大学', '虚拟内存', '操作系统', 1.5),
                ('CS408-DS-001', 'cs_408', '大学', '线性表', '数据结构', 1.2)
                """);
        jdbcTemplate.update("""
                INSERT INTO kp_dependency(prerequisite_id, topic_id, edge_type)
                VALUES ('CS408-DS-001', 'CS408-OS-011', 'hard')
                """);
        jdbcTemplate.update("""
                INSERT INTO kp_chunk(chunk_code, kp_code, content, chunk_type, source) VALUES
                ('CHK-0001', 'HS-M-FUNC-001', '函数是定义域到值域的对应关系。', 'definition', 'seed'),
                ('CHK-408-OS-011', 'CS408-OS-011', '虚拟内存通过页表映射物理页框。', 'definition', 'seed')
                """);
        jdbcTemplate.update("""
                INSERT INTO parse_task(id, task_no, trace_id, user_id, file_id, subject, page_range, status, stage,
                                       progress, retry_count, idempotent_key, pipeline_version, deleted)
                VALUES (1, 'T-SYNC-MATH', 'tr-sync-math', 1, 1, 'math_high', '1', 'SUCCEEDED', 'SUCCEEDED', 100, 0, 'sync-math', 'v1', 0),
                       (2, 'T-SYNC-CS', 'tr-sync-cs', 1, 2, 'cs_408', '1', 'SUCCEEDED', 'SUCCEEDED', 100, 0, 'sync-cs', 'v1', 0)
                """);
        jdbcTemplate.update("""
                INSERT INTO question(id, user_id, task_id, page_id, qid, stem, answer_text, mark_type, score, full_score)
                VALUES (1, 1, 1, 1, 'Q1', '数学题', '答案', 'wrong', 0, 6),
                       (2, 1, 2, 1, 'Q1', '408 题', '答案', 'wrong', 0, 6)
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
                (1, 2, 'CS408-OS-011', 0.4, 0.5, 0.45, '2026-12-09 11:00:00')
                """);
        jdbcTemplate.update("""
                INSERT INTO variant_question(id, user_id, task_id, question_id, kp_code, difficulty,
                                             stem, answer, explanation)
                VALUES (1, 1, 2, 2, 'CS408-OS-011', 1.0, '页表项有效位的作用？', '表示是否驻留', '驻留位')
                """);
    }

    @Test
    void graphContainsNodesAndBothEdgeTypes() throws Exception {
        mockMvc.perform(get("/api/export/obsidian/graph").param("subject", "cs_408")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.code").value(0))
                .andExpect(jsonPath("$.data.nodes.length()").value(greaterThan(0)))
                .andExpect(jsonPath("$.data.edges.length()").value(greaterThan(0)))
                .andExpect(jsonPath("$.data.stats.nodeCount").value(greaterThan(0)))
                .andExpect(jsonPath("$.data.stats.edgeCount").value(greaterThan(0)));

        String graphBody = mockMvc.perform(get("/api/export/obsidian/graph").param("subject", "cs_408")
                        .header("Authorization", "Bearer " + token))
                .andReturn().getResponse().getContentAsString(StandardCharsets.UTF_8);
        JsonNode result = objectMapper.readTree(graphBody);
        List<String> types = result.path("data").path("nodes").findValuesAsText("type");
        assertTrue(types.contains("moc"));
        assertTrue(types.contains("exam"));
        assertTrue(types.contains("mistake"));
        assertTrue(types.contains("knowledge"));
        List<String> relations = result.path("data").path("edges").findValuesAsText("relation");
        assertTrue(relations.contains("wikilink"));
        assertTrue(relations.contains("prerequisite"));
    }

    @Test
    void syncLocalCreatesThenPreservesUserNotes() throws Exception {
        String vaultDir = "vault-" + UUID.randomUUID().toString().substring(0, 8);
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("vaultDirName", vaultDir);
        body.put("subject", "cs_408");

        JsonNode first = postJson("/api/export/obsidian/sync-local", body);
        assertTrue(first.path("data").path("created").asInt() > 0);
        assertEquals(first.path("data").path("totalFiles").asInt(),
                first.path("data").path("created").asInt());

        Path vaultRoot = Path.of(first.path("data").path("vaultPath").asText());
        Path target = Files.walk(vaultRoot)
                .filter(path -> path.toString().contains("02-错题原子卡") && path.toString().endsWith(".md"))
                .findFirst().orElseThrow();
        String original = Files.readString(target, StandardCharsets.UTF_8);
        String userNote = "\n## 我的批注\n- 二次同步必须保留这条手写复盘\n";
        int start = original.indexOf(ObsidianVaultService.USER_NOTES_START);
        int end = original.indexOf(ObsidianVaultService.USER_NOTES_END);
        assertTrue(start >= 0 && end > start);
        String edited = original.substring(0, start + ObsidianVaultService.USER_NOTES_START.length())
                + userNote + original.substring(end);
        Files.writeString(target, edited, StandardCharsets.UTF_8);

        JsonNode second = postJson("/api/export/obsidian/sync-local", body);
        assertTrue(second.path("data").path("preservedUserNotes").asInt() > 0);
        String after = Files.readString(target, StandardCharsets.UTF_8);
        assertTrue(after.contains("二次同步必须保留这条手写复盘"));
        assertTrue(after.contains("虚拟内存") || after.contains("408"));

        Map<String, Object> evil = new LinkedHashMap<>();
        evil.put("vaultDirName", "../evil");
        mockMvc.perform(post("/api/export/obsidian/sync-local")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(evil)))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value(400));
    }

    @Test
    void importedNotesAreQueryableIsolatedAndBackfilledOnPreview() throws Exception {
        JsonNode preview = getJson("/api/export/obsidian/preview?subject=cs_408");
        String notePath = null;
        for (JsonNode file : preview.path("data").path("files")) {
            if (file.path("path").asText().startsWith("02-错题原子卡/")) {
                notePath = file.path("path").asText();
                break;
            }
        }
        assertTrue(notePath != null && !notePath.isBlank());

        String content = "# 手写复盘\n\n<!-- zhiyue:user-notes-start -->\n"
                + "## 我的复盘\n- 页表有效位决定是否触发缺页\n"
                + "<!-- zhiyue:user-notes-end -->\n";
        Map<String, Object> entry = new LinkedHashMap<>();
        entry.put("path", notePath);
        entry.put("kpCode", CS_KP);
        entry.put("content", content);
        Map<String, Object> importBody = new LinkedHashMap<>();
        importBody.put("files", List.of(entry));

        JsonNode imported = postJson("/api/export/obsidian/import-notes", importBody);
        assertEquals(1, imported.path("data").path("imported").asInt());

        mockMvc.perform(get("/api/notes").param("kpCode", CS_KP)
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.length()").value(1))
                .andExpect(jsonPath("$.data[0].noteKey").value(notePath))
                .andExpect(jsonPath("$.data[0].content").value(
                        org.hamcrest.Matchers.containsString("页表有效位决定是否触发缺页")));

        String otherToken = jwtService.issue(2L, "bob");
        mockMvc.perform(get("/api/notes")
                        .header("Authorization", "Bearer " + otherToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.length()").value(0));

        JsonNode previewAgain = getJson("/api/export/obsidian/preview?subject=cs_408");
        String backfilled = null;
        for (JsonNode file : previewAgain.path("data").path("files")) {
            if (notePath.equals(file.path("path").asText())) {
                backfilled = file.path("content").asText();
                break;
            }
        }
        assertTrue(backfilled != null && backfilled.contains("页表有效位决定是否触发缺页"));

        JsonNode importedAgain = postJson("/api/export/obsidian/import-notes", importBody);
        assertEquals(1, importedAgain.path("data").path("imported").asInt());
        mockMvc.perform(get("/api/notes").param("kpCode", CS_KP)
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.length()").value(1))
                .andExpect(jsonPath("$.data[0].noteKey").value(notePath));
    }

    private JsonNode postJson(String url, Map<String, Object> body) throws Exception {
        String response = mockMvc.perform(post(url)
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(body)))
                .andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString(StandardCharsets.UTF_8);
        return objectMapper.readTree(response);
    }

    private JsonNode getJson(String url) throws Exception {
        String response = mockMvc.perform(get(url).header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andReturn().getResponse().getContentAsString(StandardCharsets.UTF_8);
        return objectMapper.readTree(response);
    }
}
