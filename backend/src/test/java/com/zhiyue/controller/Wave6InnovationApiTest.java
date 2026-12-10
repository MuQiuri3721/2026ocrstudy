package com.zhiyue.controller;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.zhiyue.security.JwtService;
import com.zhiyue.service.AiClient;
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
import org.springframework.test.web.servlet.MvcResult;

import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class Wave6InnovationApiTest {

    private static final String MATH_KP = "HS-M-FUNC-001";
    private static final String CS_KP = "CS408-OS-011";
    private static final String CS_PREREQ = "CS408-DS-001";
    private static final List<String> VAULT_FOLDERS = List.of(
            "00-MOC", "01-试卷归档", "02-错题原子卡", "03-知识点星图", "04-个人画像");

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
        jdbcTemplate.update("DELETE FROM variant_question");
        jdbcTemplate.update("DELETE FROM question_analysis");
        jdbcTemplate.update("DELETE FROM question_kp");
        jdbcTemplate.update("DELETE FROM question");
        jdbcTemplate.update("DELETE FROM doc_page");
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
                ('CHK-0001', 'HS-M-FUNC-001', '函数是定义域到值域的对应关系，先确认定义域边界。', 'definition', 'seed'),
                ('CHK-408-OS-011', 'CS408-OS-011', '虚拟内存通过页表把虚拟地址映射到物理页框。', 'definition', 'seed')
                """);
        jdbcTemplate.update("""
                INSERT INTO parse_task(id, task_no, trace_id, user_id, file_id, subject, page_range, status, stage,
                                       progress, retry_count, idempotent_key, pipeline_version, deleted)
                VALUES (1, 'T-W6-MATH', 'tr-w6-math', 1, 1, 'math_high', '1', 'SUCCEEDED', 'SUCCEEDED', 100, 0, 'w6-math', 'v1', 0),
                       (2, 'T-W6-CS', 'tr-w6-cs', 1, 2, 'cs_408', '1', 'SUCCEEDED', 'SUCCEEDED', 100, 0, 'w6-cs', 'v1', 0)
                """);
        jdbcTemplate.update("""
                INSERT INTO question(id, user_id, task_id, page_id, qid, stem, answer_text, mark_type, score, full_score)
                VALUES (1, 1, 1, 1, 'Q1', '已知函数 f(x)=x^2-4x+3，求单调递减区间。', 'x<2', 'wrong', 0, 6),
                       (2, 1, 2, 1, 'Q1', '说明虚拟内存页表项中有效位与访问位的作用。', '有效位表示是否驻留', 'wrong', 0, 6)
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
        jdbcTemplate.update("""
                INSERT INTO review_item(user_id, question_id, state, stability, difficulty, due_at, reps, lapses)
                VALUES (1, 2, 'REVIEW', 2, 5, '2026-12-09 08:00:00', 1, 0)
                """);
        jdbcTemplate.update("""
                INSERT INTO variant_question(id, user_id, task_id, question_id, kp_code, difficulty,
                                             stem, answer, explanation)
                VALUES (1, 1, 1, 1, 'HS-M-FUNC-001', 1.0,
                        '求函数 f(x)=x^2-6x+5 的单调递减区间。', 'x<3', '对称轴 x=3，开口向上，左侧递减。')
                """);
    }

    @Test
    void profileOverviewReturnsFiveDimensionsAndFiltersBySubject() throws Exception {
        mockMvc.perform(get("/api/profile/overview")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.code").value(0))
                .andExpect(jsonPath("$.data.dimensions.length()").value(5))
                .andExpect(jsonPath("$.data.dimensions[0].name").value("概念精准度"))
                .andExpect(jsonPath("$.data.archetype.code").isNotEmpty())
                .andExpect(jsonPath("$.data.archetype.title").isNotEmpty())
                .andExpect(jsonPath("$.data.errorDna.length()").value(2))
                .andExpect(jsonPath("$.data.leverageTargets.length()").value(2))
                .andExpect(jsonPath("$.data.studyPlan.length()").value(7))
                .andExpect(jsonPath("$.data.stats.totalTasks").value(2))
                .andExpect(jsonPath("$.data.stats.totalQuestions").value(2))
                .andExpect(jsonPath("$.data.stats.subject").value("all"));

        mockMvc.perform(get("/api/profile/overview").param("subject", "cs_408")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.dimensions.length()").value(5))
                .andExpect(jsonPath("$.data.errorDna.length()").value(1))
                .andExpect(jsonPath("$.data.errorDna[0].type").value("计算失误"))
                .andExpect(jsonPath("$.data.leverageTargets.length()").value(1))
                .andExpect(jsonPath("$.data.leverageTargets[0].kpCode").value(CS_KP))
                .andExpect(jsonPath("$.data.leverageTargets[0].prereqCodes[0]").value(CS_PREREQ))
                .andExpect(jsonPath("$.data.studyPlan.length()").value(7))
                .andExpect(jsonPath("$.data.stats.totalTasks").value(1))
                .andExpect(jsonPath("$.data.stats.totalQuestions").value(1))
                .andExpect(jsonPath("$.data.stats.subject").value("cs_408"));
    }

    @Test
    void obsidianPreviewContainsFiveFoldersAndWikilinks() throws Exception {
        MvcResult result = mockMvc.perform(get("/api/export/obsidian/preview")
                        .param("subject", "cs_408")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.code").value(0))
                .andExpect(jsonPath("$.data.totalWikilinks").value(org.hamcrest.Matchers.greaterThan(0)))
                .andReturn();

        JsonNode files = objectMapper.readTree(
                result.getResponse().getContentAsString(StandardCharsets.UTF_8)).path("data").path("files");
        Set<String> folders = new HashSet<>();
        Set<String> paths = new HashSet<>();
        files.forEach(file -> {
            folders.add(file.path("folder").asText());
            paths.add(file.path("path").asText());
        });

        assertTrue(folders.containsAll(VAULT_FOLDERS), "Vault 必须包含五类目录，实际：" + folders);
        assertTrue(paths.contains("00-MOC/知阅学习地图.md"));
        assertTrue(paths.stream().anyMatch(path -> path.startsWith("02-错题原子卡/")));
        assertTrue(paths.stream().anyMatch(path -> path.startsWith("03-知识点星图/")));
    }

    @Test
    void obsidianVaultZipContainsMocFlashcardAndNotesMarker() throws Exception {
        MvcResult result = mockMvc.perform(get("/api/export/obsidian/vault")
                        .param("subject", "cs_408")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andReturn();

        String contentType = result.getResponse().getContentType();
        assertNotNull(contentType);
        assertTrue(contentType.startsWith("application/zip"), "实际 Content-Type：" + contentType);

        Map<String, String> entries = unzip(result.getResponse().getContentAsByteArray());
        assertTrue(entries.containsKey("00-MOC/知阅学习地图.md"), "ZIP 缺少 MOC 入口：" + entries.keySet());
        assertTrue(entries.keySet().stream().anyMatch(path -> path.startsWith("02-错题原子卡/")));
        assertTrue(entries.keySet().stream().anyMatch(path -> path.startsWith("03-知识点星图/")));

        String moc = entries.get("00-MOC/知阅学习地图.md");
        assertTrue(moc.contains("[[认知画像与7日攻坚处方]]"), "MOC 缺少 Wikilink");
        assertTrue(entries.values().stream().anyMatch(content -> content.contains("#flashcard")),
                "ZIP 缺少 #flashcard 标记");
        assertTrue(entries.values().stream()
                        .anyMatch(content -> content.contains("<!-- zhiyue:user-notes-start -->")),
                "ZIP 缺少用户笔记保留区标记");
    }

    @Test
    void socraticThreeStepsAreSpoilerFreeAndTenantIsolated() throws Exception {
        mockMvc.perform(post("/api/questions/1/socratic")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"step\":1,\"userThought\":\"先看定义域\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.code").value(0))
                .andExpect(jsonPath("$.data.step").value(1))
                .andExpect(jsonPath("$.data.stepTitle").value("审题与前置定位"))
                .andExpect(jsonPath("$.data.spoilerFree").value(true))
                .andExpect(jsonPath("$.data.guide").isNotEmpty())
                .andExpect(jsonPath("$.data.question").isNotEmpty())
                .andExpect(jsonPath("$.data.focusPoint").value("函数的概念与表示"))
                .andExpect(jsonPath("$.data.citations[0]").value("CHK-0001"))
                .andExpect(jsonPath("$.data.model").value("local_knowledge_guard"));

        mockMvc.perform(post("/api/questions/1/socratic")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"step\":2}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.step").value(2))
                .andExpect(jsonPath("$.data.stepTitle").value("方法破冰脚手架"))
                .andExpect(jsonPath("$.data.spoilerFree").value(true));

        mockMvc.perform(post("/api/questions/1/socratic")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"step\":3}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.step").value(3))
                .andExpect(jsonPath("$.data.stepTitle").value("核对溯源拆解"))
                .andExpect(jsonPath("$.data.spoilerFree").value(false));

        String otherToken = jwtService.issue(2L, "bob");
        mockMvc.perform(post("/api/questions/1/socratic")
                        .header("Authorization", "Bearer " + otherToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"step\":1}"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value(404));
    }

    @Test
    void variantPracticeUpdatesMasteryAndWritesSnapshots() throws Exception {
        mockMvc.perform(post("/api/variants/1/practice")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"result\":\"correct\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.code").value(0))
                .andExpect(jsonPath("$.data.result").value("correct"))
                .andExpect(jsonPath("$.data.kpCode").value(MATH_KP))
                .andExpect(jsonPath("$.data.masteryBefore").value(0.6))
                .andExpect(jsonPath("$.data.masteryAfter").value(0.7));

        Map<String, Object> mastery = jdbcTemplate.queryForMap(
                "SELECT score, evidence FROM mastery WHERE user_id=1 AND kp_code=?", MATH_KP);
        assertEquals(0.7, ((Number) mastery.get("score")).doubleValue(), 0.001);
        assertEquals(3.6, ((Number) mastery.get("evidence")).doubleValue(), 0.01);

        Map<String, Object> firstSnapshot = jdbcTemplate.queryForMap(
                "SELECT * FROM mastery_snapshot WHERE user_id=1 ORDER BY id DESC LIMIT 1");
        assertEquals(0.6, ((Number) firstSnapshot.get("mastery_before")).doubleValue(), 0.001);
        assertEquals(0.7, ((Number) firstSnapshot.get("mastery_after")).doubleValue(), 0.001);

        mockMvc.perform(post("/api/variants/1/practice")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"result\":\"wrong\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.result").value("wrong"))
                .andExpect(jsonPath("$.data.masteryBefore").value(0.7))
                .andExpect(jsonPath("$.data.masteryAfter").value(0.587));

        Integer snapshotCount = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM mastery_snapshot WHERE user_id=1 AND kp_code=?", Integer.class, MATH_KP);
        assertEquals(3, snapshotCount);

        mockMvc.perform(post("/api/variants/1/practice")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"result\":\"maybe\"}"))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value(400));

        String otherToken = jwtService.issue(2L, "bob");
        mockMvc.perform(post("/api/variants/1/practice")
                        .header("Authorization", "Bearer " + otherToken)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"result\":\"correct\"}"))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value(404));
    }

    private Map<String, String> unzip(byte[] bytes) throws Exception {
        Map<String, String> entries = new HashMap<>();
        try (ZipInputStream zis = new ZipInputStream(new ByteArrayInputStream(bytes), StandardCharsets.UTF_8)) {
            ZipEntry entry;
            while ((entry = zis.getNextEntry()) != null) {
                entries.put(entry.getName(), new String(zis.readAllBytes(), StandardCharsets.UTF_8));
                zis.closeEntry();
            }
        }
        return entries;
    }
}
