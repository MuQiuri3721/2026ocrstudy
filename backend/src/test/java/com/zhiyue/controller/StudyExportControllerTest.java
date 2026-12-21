package com.zhiyue.controller;

import com.zhiyue.security.JwtService;
import org.apache.pdfbox.Loader;
import org.apache.pdfbox.pdmodel.PDDocument;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.sql.Statement;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

import static org.hamcrest.Matchers.containsString;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(properties = "app.frontend.base-url=https://study.example.test/")
@AutoConfigureMockMvc
@ActiveProfiles("test")
class StudyExportControllerTest {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @Autowired
    private JwtService jwtService;

    private String authorization;
    private String otherAuthorization;

    @BeforeEach
    void setUp() {
        authorization = "Bearer " + jwtService.issue(1L, "alice");
        otherAuthorization = "Bearer " + jwtService.issue(2L, "bob");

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
                ('HS-M-DERIV-001', 'math_high', '高中', '导数与单调性', '导数', 1.4)
                """);
        jdbcTemplate.update("""
                INSERT INTO kp_dependency(prerequisite_id, topic_id, edge_type)
                VALUES ('HS-M-FUNC-001', 'HS-M-DERIV-001', 'hard')
                """);
        jdbcTemplate.update("""
                INSERT INTO kp_chunk(chunk_code, kp_code, content, chunk_type, source) VALUES
                ('CHK-FUNC-1', 'HS-M-FUNC-001', '函数是定义域到值域的对应关系，先确认定义域。', 'definition', 'seed'),
                ('CHK-DERIV-1', 'HS-M-DERIV-001', '导数符号决定函数单调性，注意端点与不可导点。', 'method', 'seed')
                """);
        jdbcTemplate.update("""
                INSERT INTO parse_task(id, task_no, trace_id, user_id, file_id, subject, page_range, status, stage,
                                       progress, retry_count, idempotent_key, pipeline_version, deleted)
                VALUES (1, 'T-EXPORT-1', 'tr-export', 1, 1, 'math_high', '1', 'SUCCEEDED', 'SUCCEEDED',
                        100, 0, 'export-key', 'v1', 0)
                """);
        jdbcTemplate.update("""
                INSERT INTO question(id, user_id, task_id, page_id, qid, stem, answer_text, mark_type,
                                     score, full_score, difficulty)
                VALUES (101, 1, 1, 1, 'Q1', '已知函数 f(x)=x^2-4x+3，求单调递减区间。', 'x<2', 'wrong', 0, 6, 1.0),
                       (102, 1, 1, 1, 'Q2', '讨论 f(x)=x^3-3x 的极值点。', 'x=±1', 'half', 3, 6, 1.2),
                       (103, 1, 1, 1, 'Q3', '写出函数定义域。', 'R', 'correct', 6, 6, 0.8)
                """);
        jdbcTemplate.update("""
                INSERT INTO question_kp(user_id, question_id, kp_code, confidence) VALUES
                (1, 101, 'HS-M-FUNC-001', 0.9),
                (1, 102, 'HS-M-DERIV-001', 0.8),
                (1, 103, 'HS-M-FUNC-001', 0.7)
                """);
        jdbcTemplate.update("""
                INSERT INTO question_analysis(user_id, task_id, question_id, error_type, claims_json,
                                              citations_json, root_cause_chain, min_support_sim, is_refused)
                VALUES (1, 1, 101, '概念混淆', '[{"claim_id":"c1","text":"先判断定义域再求导。"}]',
                        '[{"claim_id":"c1","chunk_codes":["CHK-FUNC-1"]}]',
                        '[{"code":"HS-M-FUNC-001"}]', 0.8, 0),
                       (1, 1, 102, '计算失误', '[{"claim_id":"c2","text":"极值点需要检查二阶导数。"}]',
                        '[{"claim_id":"c2","chunk_codes":["CHK-DERIV-1"]}]',
                        '[{"code":"HS-M-DERIV-001"}]', 0.9, 0)
                """);
        jdbcTemplate.update("""
                INSERT INTO variant_question(id, user_id, task_id, question_id, kp_code, difficulty,
                                             stem, answer, explanation)
                VALUES (201, 1, 1, 101, 'HS-M-FUNC-001', 1.1,
                        '变式：求 f(x)=x^2-6x+5 的单调递增区间。', 'x>3', '配方后看对称轴。')
                """);
    }

    @Test
    void exportedQrLinksUseConfiguredPublicSite() throws Exception {
        mockMvc.perform(get("/api/export/practice-sheet/preview")
                        .param("taskId", "1")
                        .header("Authorization", authorization))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.qrTargetUrl").value("https://study.example.test/task/1"))
                .andExpect(jsonPath("$.data.sections[0].items[0].qrUrl", containsString("https://study.example.test/task/1?")));
    }

    @Test
    void previewReturnsStructuredSheetAndQrLink() throws Exception {
        mockMvc.perform(get("/api/export/practice-sheet/preview")
                        .param("subject", "math_high")
                        .header("Authorization", authorization))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.code").value(0))
                .andExpect(jsonPath("$.data.subject").value("math_high"))
                .andExpect(jsonPath("$.data.subjectName").value("高中数学"))
                .andExpect(jsonPath("$.data.totalQuestions").value(3))
                .andExpect(jsonPath("$.data.estimatedMinutes").value(12))
                .andExpect(jsonPath("$.data.qrTargetUrl", containsString("/review")))
                .andExpect(jsonPath("$.data.sections[0].items[0].qrUrl", containsString("/task/1")))
                .andExpect(jsonPath("$.data.sections[0].items[0].answerSpaceLines").value(4));
    }

    @Test
    void previewWithTaskIdUsesTaskQrTarget() throws Exception {
        mockMvc.perform(get("/api/export/practice-sheet/preview")
                        .param("taskId", "1")
                        .header("Authorization", authorization))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.totalQuestions").value(3))
                .andExpect(jsonPath("$.data.qrTargetUrl", containsString("/task/1")));
    }

    @Test
    void ankiApkgContainsQueryableSqliteAndMedia() throws Exception {
        MvcResult result = mockMvc.perform(get("/api/export/anki/apkg")
                        .param("subject", "math_high")
                        .header("Authorization", authorization))
                .andExpect(status().isOk())
                .andExpect(content().contentType(MediaType.APPLICATION_OCTET_STREAM))
                .andReturn();

        byte[] body = result.getResponse().getContentAsByteArray();
        assertTrue(body.length > 4 && body[0] == 'P' && body[1] == 'K');

        Map<String, byte[]> entries = unzip(body);
        assertTrue(entries.containsKey("collection.anki2"));
        assertEquals("{}", new String(entries.get("media"), StandardCharsets.UTF_8));

        Path database = Files.createTempFile("zhiyue-anki-test-", ".anki2");
        try {
            Files.write(database, entries.get("collection.anki2"));
            try (Connection connection = DriverManager.getConnection(
                    "jdbc:sqlite:" + database.toAbsolutePath())) {
                assertEquals(1, count(connection, "SELECT COUNT(*) FROM col"));
                assertEquals(5, count(connection, "SELECT COUNT(*) FROM notes"));
                assertEquals(5, count(connection, "SELECT COUNT(*) FROM cards"));
                Set<String> tables = queryStrings(connection,
                        "SELECT name FROM sqlite_master WHERE type='table'");
                assertTrue(tables.containsAll(Set.of("col", "notes", "cards", "revlog", "graves")));
                Set<String> tags = queryStrings(connection, "SELECT tags FROM notes");
                assertTrue(tags.stream().anyMatch(tag -> tag.contains("zhiyue::math_high")));
                assertTrue(tags.stream().anyMatch(tag -> tag.contains("kp::HS-M-FUNC-001")));
                assertTrue(tags.stream().anyMatch(tag -> tag.contains("type::wrong")));
                assertTrue(tags.stream().anyMatch(tag -> tag.contains("type::card")));
            }
        } finally {
            Files.deleteIfExists(database);
        }
    }

    @Test
    void pdfContainsReadableChineseUsingBundledFont() throws Exception {
        try (PDDocument document = Loader.loadPDF(downloadPdf(true))) {
            String text = new org.apache.pdfbox.text.PDFTextStripper().getText(document);
            assertTrue(text.contains("知阅启思"), "PDF 中文标题必须可读取，不能变成问号");
            assertTrue(text.contains("单调"), "PDF 中文题干必须保留");
            boolean bundled = false;
            var resources = document.getPage(0).getResources();
            for (var name : resources.getFontNames()) {
                if (resources.getFont(name).getName().contains("ZhiYueCJK")) bundled = true;
            }
            assertTrue(bundled, "PDF 应使用随 JAR 交付的字体，而非依赖开发机系统字体");
        }
    }

    @Test
    void pdfWithAnswersHasAtLeastAsManyPagesAsWithout() throws Exception {
        byte[] withAnswers = downloadPdf(true);
        byte[] withoutAnswers = downloadPdf(false);

        assertTrue(withAnswers.length > 4);
        assertEquals("%PDF", new String(withAnswers, 0, 4, StandardCharsets.US_ASCII));
        assertEquals("%PDF", new String(withoutAnswers, 0, 4, StandardCharsets.US_ASCII));

        try (PDDocument withDoc = Loader.loadPDF(withAnswers);
             PDDocument withoutDoc = Loader.loadPDF(withoutAnswers)) {
            assertTrue(withoutDoc.getNumberOfPages() >= 1);
            assertTrue(withDoc.getNumberOfPages() >= withoutDoc.getNumberOfPages());
        }
    }

    @Test
    void crossUserExportsDoNotLeakDemoWrongQuestions() throws Exception {
        mockMvc.perform(get("/api/export/practice-sheet/preview")
                        .param("subject", "math_high")
                        .header("Authorization", otherAuthorization))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.totalQuestions").value(0))
                .andExpect(jsonPath("$.data.sections").isEmpty());

        MvcResult result = mockMvc.perform(get("/api/export/anki/apkg")
                        .param("subject", "math_high")
                        .header("Authorization", otherAuthorization))
                .andExpect(status().isOk())
                .andReturn();
        Map<String, byte[]> entries = unzip(result.getResponse().getContentAsByteArray());
        Path database = Files.createTempFile("zhiyue-anki-empty-", ".anki2");
        try {
            Files.write(database, entries.get("collection.anki2"));
            try (Connection connection = DriverManager.getConnection(
                    "jdbc:sqlite:" + database.toAbsolutePath())) {
                assertEquals(0, count(connection, "SELECT COUNT(*) FROM notes"));
                assertEquals(0, count(connection, "SELECT COUNT(*) FROM cards"));
            }
        } finally {
            Files.deleteIfExists(database);
        }
    }

    @Test
    void emptyUserStillGetsValidPdf() throws Exception {
        MvcResult result = mockMvc.perform(get("/api/export/practice-sheet/pdf")
                        .param("includeAnswers", "true")
                        .header("Authorization", otherAuthorization))
                .andExpect(status().isOk())
                .andExpect(content().contentType(MediaType.APPLICATION_PDF))
                .andReturn();
        byte[] body = result.getResponse().getContentAsByteArray();
        try (PDDocument document = Loader.loadPDF(body)) {
            assertTrue(document.getNumberOfPages() >= 1);
        }
    }

    private byte[] downloadPdf(boolean includeAnswers) throws Exception {
        MvcResult result = mockMvc.perform(get("/api/export/practice-sheet/pdf")
                        .param("subject", "math_high")
                        .param("includeAnswers", String.valueOf(includeAnswers))
                        .header("Authorization", authorization))
                .andExpect(status().isOk())
                .andExpect(content().contentType(MediaType.APPLICATION_PDF))
                .andReturn();
        return result.getResponse().getContentAsByteArray();
    }

    private static Map<String, byte[]> unzip(byte[] content) throws Exception {
        Map<String, byte[]> entries = new LinkedHashMap<>();
        try (ZipInputStream zip = new ZipInputStream(new ByteArrayInputStream(content))) {
            ZipEntry entry;
            while ((entry = zip.getNextEntry()) != null) {
                entries.put(entry.getName(), zip.readAllBytes());
            }
        }
        return entries;
    }

    private static int count(Connection connection, String sql) throws SQLException {
        try (Statement statement = connection.createStatement();
             ResultSet resultSet = statement.executeQuery(sql)) {
            return resultSet.next() ? resultSet.getInt(1) : 0;
        }
    }

    private static Set<String> queryStrings(Connection connection, String sql) throws SQLException {
        try (Statement statement = connection.createStatement();
             ResultSet resultSet = statement.executeQuery(sql)) {
            java.util.Set<String> values = new java.util.LinkedHashSet<>();
            while (resultSet.next()) {
                values.add(resultSet.getString(1));
            }
            return values;
        }
    }
}
