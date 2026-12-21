package com.zhiyue.controller;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.HexFormat;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class CallbackResultPersistenceTest {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private ObjectMapper objectMapper;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @Value("${app.ai.sign-secret}")
    private String secret;

    @BeforeEach
    void setUp() {
        jdbcTemplate.update("DELETE FROM review_item");
        jdbcTemplate.update("DELETE FROM variant_question");
        jdbcTemplate.update("DELETE FROM question_analysis");
        jdbcTemplate.update("DELETE FROM analysis_result");
        jdbcTemplate.update("DELETE FROM question_kp");
        jdbcTemplate.update("DELETE FROM question");
        jdbcTemplate.update("DELETE FROM doc_page");
        jdbcTemplate.update("DELETE FROM parse_task");
        jdbcTemplate.update("""
                INSERT INTO parse_task
                (task_no, trace_id, user_id, file_id, subject, page_range, status, stage, progress,
                 retry_count, idempotent_key, pipeline_version, deleted)
                VALUES ('T-CB-RESULT', 'tr-cb-result', 1, 1, 'math_high', '1', 'QUEUED', 'QUEUED', 0,
                        0, 'key-cb-result', 'v1', 0)
                """);
    }

    @Test
    void terminalResultIsPersistedIdempotentlyAndEnqueuesWrongQuestions() throws Exception {
        String body = callbackBody("PARTIAL", 0);

        JsonNode first = sendCallback(body);
        assertTrue(first.path("applied").asBoolean());
        assertEquals(1, first.path("persisted").path("pages").asInt());
        assertEquals(3, first.path("persisted").path("questions").asInt());
        assertEquals(2, first.path("persisted").path("reviewEnqueued").asInt());
        assertCounts(1, 3, 2, 1, 1, 2);

        String succeeded = callbackBody("SUCCEEDED", 0);
        JsonNode second = sendCallback(succeeded);
        assertTrue(second.path("applied").asBoolean());
        assertCounts(1, 3, 2, 1, 1, 2);

        JsonNode duplicate = sendCallback(succeeded);
        assertEquals(false, duplicate.path("applied").asBoolean());
        assertCounts(1, 3, 2, 1, 1, 2);

        String claims = jdbcTemplate.queryForObject(
                "SELECT claims_json FROM question_analysis WHERE question_id="
                        + "(SELECT id FROM question WHERE qid='Q1')", String.class);
        assertTrue(claims.contains("先判断对称轴"));
        String citations = jdbcTemplate.queryForObject(
                "SELECT citations_json FROM question_analysis WHERE question_id="
                        + "(SELECT id FROM question WHERE qid='Q1')", String.class);
        assertTrue(citations.contains("CHK-0002"));
        String originalStem = jdbcTemplate.queryForObject(
                "SELECT original_stem FROM question WHERE qid='Q1'", String.class);
        assertEquals("1. 已知函数 f(x)=x^2-4x+3。", originalStem);
        Integer needsReview = jdbcTemplate.queryForObject(
                "SELECT needs_review FROM question WHERE qid='Q1'", Integer.class);
        assertEquals(1, needsReview);
        String vlmCandidate = jdbcTemplate.queryForObject(
                "SELECT vlm_candidate_stem FROM question WHERE qid='Q1'", String.class);
        assertEquals("1. 已知函数 $f(x)=x^2-4x+3$。", vlmCandidate);
        String summary = jdbcTemplate.queryForObject(
                "SELECT summary FROM analysis_result WHERE task_id="
                        + "(SELECT id FROM parse_task WHERE task_no='T-CB-RESULT')", String.class);
        assertTrue(summary.contains("识别 3 道题"));

        // 模拟人工校对后重新归因（retryCount=1）：回调不得覆盖人工已校对的题干与批改
        jdbcTemplate.update(
                "UPDATE question SET stem='人工校对后题干', is_reviewed=1, needs_review=0 WHERE qid='Q1'");
        jdbcTemplate.update("UPDATE parse_task SET retry_count=1, status='RETRIEVING' WHERE task_no='T-CB-RESULT'");
        JsonNode reanalyzed = sendCallback(callbackBody("SUCCEEDED", 1, "变式：求 f(x)=x^2-4x 的单调区间。"));
        assertTrue(reanalyzed.path("applied").asBoolean());
        String preservedStem = jdbcTemplate.queryForObject(
                "SELECT stem FROM question WHERE qid='Q1'", String.class);
        assertEquals("人工校对后题干", preservedStem);
        // 重新归因产生的新变式要替换旧变式，而不是按 stem 去重后越滚越多
        assertEquals(1, count("variant_question"));
        assertEquals("变式：求 f(x)=x^2-4x 的单调区间。", jdbcTemplate.queryForObject(
                "SELECT stem FROM variant_question", String.class));
    }

    @Test
    void reanalysisReplacesRemovedDerivedDataAndWrongReview() throws Exception {
        sendCallback(callbackBody("SUCCEEDED", 0));
        jdbcTemplate.update("UPDATE parse_task SET retry_count=1, status='RETRIEVING' WHERE task_no='T-CB-RESULT'");
        com.fasterxml.jackson.databind.node.ObjectNode next = (com.fasterxml.jackson.databind.node.ObjectNode)
                objectMapper.readTree(callbackBody("SUCCEEDED", 1));
        com.fasterxml.jackson.databind.node.ObjectNode result = (com.fasterxml.jackson.databind.node.ObjectNode) next.path("result");
        com.fasterxml.jackson.databind.node.ObjectNode q1 = (com.fasterxml.jackson.databind.node.ObjectNode) result.path("questions").get(0);
        q1.put("markType", "correct");
        q1.set("kpCodes", objectMapper.valueToTree(List.of("KP-REPLACED")));
        result.set("analyses", objectMapper.createArrayNode());
        result.set("variants", objectMapper.createArrayNode());
        sendCallback(objectMapper.writeValueAsString(next));
        assertEquals(0, count("question_analysis"));
        assertEquals(0, count("variant_question"));
        assertEquals(0, jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM question_kp WHERE kp_code='HS-M-FUNC-001'", Integer.class));
        assertEquals(1, jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM question_kp WHERE kp_code='KP-REPLACED'", Integer.class));
        assertEquals(1, count("review_item")); // Q2 仍为半对；Q1 已纠正，不再排入错题队列。
    }

    private void assertCounts(int pages, int questions, int kpLinks, int analyses, int variants, int reviews) {
        assertEquals(pages, count("doc_page"));
        assertEquals(questions, count("question"));
        assertEquals(kpLinks, count("question_kp"));
        assertEquals(analyses, count("question_analysis"));
        assertEquals(variants, count("variant_question"));
        assertEquals(reviews, count("review_item"));
        assertEquals(1, count("analysis_result"));
    }

    private Integer count(String table) {
        return jdbcTemplate.queryForObject("SELECT COUNT(*) FROM " + table, Integer.class);
    }

    private JsonNode sendCallback(String body) throws Exception {
        String timestamp = String.valueOf(Instant.now().getEpochSecond());
        MvcResult result = mockMvc.perform(post("/internal/callback")
                        .contentType(MediaType.APPLICATION_JSON)
                        .header("X-Timestamp", timestamp)
                        .header("X-Sign", sign(timestamp, body))
                        .header("X-Trace-Id", "tr-cb-result")
                        .content(body))
                .andExpect(status().isOk())
                .andReturn();
        return objectMapper.readTree(result.getResponse().getContentAsString());
    }

    private String callbackBody(String status, int retryCount) throws Exception {
        return callbackBody(status, retryCount, "变式：求 f(x)=x^2+2x 的单调区间。");
    }

    private String callbackBody(String status, int retryCount, String variantStem) throws Exception {
        Map<String, Object> page = new LinkedHashMap<>();
        page.put("pageNo", 1);
        page.put("rawImagePath", "uploads/demo.png");
        page.put("layout", "single_column");
        page.put("rawWidth", 800);
        page.put("rawHeight", 1000);
        page.put("processedWidth", 800);
        page.put("processedHeight", 1000);
        page.put("avgConfidence", 0.81);

        Map<String, Object> q1 = question("Q1", "wrong", List.of("HS-M-FUNC-001"));
        Map<String, Object> q2 = question("Q2", "half", List.of("HS-M-FUNC-002"));
        Map<String, Object> q3 = question("Q3", "correct", List.of());

        Map<String, Object> analysis = new LinkedHashMap<>();
        analysis.put("qid", "Q1");
        analysis.put("errorType", "概念混淆");
        analysis.put("claims", List.of(Map.of("claim_id", "c1", "text", "先判断对称轴再求单调区间")));
        analysis.put("citations", List.of(Map.of("claim_id", "c1", "chunk_codes", List.of("CHK-0002"))));
        analysis.put("rootCauseChain", List.of(Map.of("code", "HS-M-FUNC-001")));
        analysis.put("minSupportSim", 0.82);
        analysis.put("isRefused", false);

        Map<String, Object> variant = new LinkedHashMap<>();
        variant.put("qid", "Q1");
        variant.put("kpCode", "HS-M-FUNC-001");
        variant.put("difficulty", 1.0);
        variant.put("stem", variantStem);
        variant.put("answer", "x<-1");
        variant.put("explanation", "配方后看对称轴。");

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("pages", List.of(page));
        result.put("questions", List.of(q1, q2, q3));
        result.put("analyses", List.of(analysis));
        result.put("variants", List.of(variant));
        result.put("summary", "本次识别 3 道题，覆盖 2 个知识点。");
        result.put("weakPoints", List.of("HS-M-FUNC-001", "HS-M-FUNC-002"));
        result.put("model", "mock");
        result.put("promptVer", "v1");

        Map<String, Object> body = new LinkedHashMap<>();
        body.put("taskNo", "T-CB-RESULT");
        body.put("status", status);
        body.put("stage", status);
        body.put("progress", 100);
        body.put("retryCount", retryCount);
        body.put("errorMsg", null);
        body.put("result", result);
        return objectMapper.writeValueAsString(body);
    }

    private Map<String, Object> question(String qid, String markType, List<String> kpCodes) {
        Map<String, Object> question = new LinkedHashMap<>();
        question.put("qid", qid);
        question.put("pageNo", 1);
        question.put("bbox", List.of(80, 120, 900, 180));
        question.put("bboxCoord", "processed");
        question.put("stem", qid.equals("Q1") ? "1. 已知函数 f(x)=x^2-4x+3。" : qid + " 题干");
        question.put("originalStem", qid.equals("Q1") ? "1. 已知函数 f(x)=x^2-4x+3。" : qid + " 题干");
        question.put("answerText", "x=2");
        question.put("originalAnswer", "x=2");
        question.put("markType", markType);
        question.put("score", markType.equals("correct") ? 6 : (markType.equals("half") ? 3 : 0));
        question.put("fullScore", 6);
        question.put("difficulty", 1.0);
        question.put("ocrConfidence", qid.equals("Q1") ? 0.58 : 0.9);
        question.put("needsReview", qid.equals("Q1"));
        if (qid.equals("Q1")) {
            question.put("vlmCandidateStem", "1. 已知函数 $f(x)=x^2-4x+3$。");
            question.put("vlmCandidateAnswer", "$x=2$");
            question.put("reviewReason", "vlm_conflict");
            question.put("vlmEditRatio", 0.55);
        }
        question.put("kpCodes", kpCodes);
        return question;
    }

    private String sign(String timestamp, String body) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret.getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
        mac.update((timestamp + "\n").getBytes(StandardCharsets.UTF_8));
        return HexFormat.of().formatHex(mac.doFinal(body.getBytes(StandardCharsets.UTF_8)));
    }
}
