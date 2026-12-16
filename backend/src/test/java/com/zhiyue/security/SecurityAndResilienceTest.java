package com.zhiyue.security;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.zhiyue.common.UserContext;
import com.zhiyue.service.AiClient;
import com.zhiyue.service.ResultService;
import com.zhiyue.service.TaskService;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.SpyBean;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.anyMap;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doNothing;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class SecurityAndResilienceTest {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private ObjectMapper objectMapper;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @Autowired
    private JwtService jwtService;

    @Autowired
    private TaskService taskService;

    @Autowired
    private ResultService resultService;

    @SpyBean
    private AiClient aiClient;

    @Value("${app.ai.sign-secret}")
    private String secret;

    private String tokenA;
    private String tokenB;
    private long fileId;
    private long taskId;
    private long questionId;
    private long reviewItemId;

    @BeforeEach
    void setUp() {
        doNothing().when(aiClient).submit(anyMap(), anyString());
        for (String table : new String[]{"task_dead_letter", "review_item", "question_analysis",
                "variant_question", "analysis_result", "question_kp", "question", "parse_task", "file_record"}) {
            jdbcTemplate.update("DELETE FROM " + table);
        }

        jdbcTemplate.update("""
                INSERT INTO file_record(user_id, original_name, storage_path, sha256)
                VALUES (1, 'a.png', '2026-12/a.png', 'sha-security')
                """);
        fileId = jdbcTemplate.queryForObject("SELECT id FROM file_record", Long.class);

        jdbcTemplate.update("""
                INSERT INTO parse_task(task_no, trace_id, user_id, file_id, subject, page_range, status, stage,
                                       progress, retry_count, idempotent_key, pipeline_version, deleted)
                VALUES ('T-SEC-1', 'tr-sec', 1, ?, 'math_high', '1-2', 'QUEUED', 'QUEUED', 0, 0, 'key-sec', 'v1', 0)
                """, fileId);
        taskId = jdbcTemplate.queryForObject("SELECT id FROM parse_task WHERE task_no='T-SEC-1'", Long.class);

        jdbcTemplate.update("""
                INSERT INTO question(user_id, task_id, page_id, qid, stem, answer_text, mark_type, score, full_score)
                VALUES (1, ?, 1, 'Q1', '题干', '答案', 'wrong', 0, 6)
                """, taskId);
        questionId = jdbcTemplate.queryForObject("SELECT id FROM question WHERE qid='Q1'", Long.class);

        jdbcTemplate.update("""
                INSERT INTO review_item(user_id, question_id, state, stability, difficulty, due_at, reps, lapses)
                VALUES (1, ?, 'REVIEW', 4, 5, CURRENT_TIMESTAMP, 1, 0)
                """, questionId);
        reviewItemId = jdbcTemplate.queryForObject("SELECT id FROM review_item", Long.class);

        tokenA = jwtService.issue(1L, "alice");
        tokenB = jwtService.issue(2L, "bob");
    }

    @AfterEach
    void tearDown() {
        UserContext.clear();
    }

    @Test
    void otherUserCannotTouchAnyResource() throws Exception {
        String authB = "Bearer " + tokenB;
        String emptyJson = "{}";

        mockMvc.perform(get("/api/tasks/" + taskId).header("Authorization", authB)).andExpect(status().isNotFound());
        mockMvc.perform(post("/api/tasks/" + taskId + "/retry").header("Authorization", authB)).andExpect(status().isNotFound());
        mockMvc.perform(post("/api/tasks/" + taskId + "/reanalyze").header("Authorization", authB)).andExpect(status().isNotFound());
        mockMvc.perform(delete("/api/tasks/" + taskId).header("Authorization", authB)).andExpect(status().isNotFound());
        mockMvc.perform(get("/api/tasks/" + taskId + "/questions").header("Authorization", authB)).andExpect(status().isNotFound());
        mockMvc.perform(get("/api/tasks/" + taskId + "/analysis").header("Authorization", authB)).andExpect(status().isNotFound());
        mockMvc.perform(get("/api/tasks/" + taskId + "/variants").header("Authorization", authB)).andExpect(status().isNotFound());
        mockMvc.perform(get("/api/tasks/" + taskId + "/export/markdown").header("Authorization", authB)).andExpect(status().isNotFound());
        mockMvc.perform(patch("/api/questions/" + questionId).header("Authorization", authB)
                .contentType(MediaType.APPLICATION_JSON).content(emptyJson)).andExpect(status().isNotFound());
        mockMvc.perform(post("/api/review/" + reviewItemId + "/rate").header("Authorization", authB)
                .contentType(MediaType.APPLICATION_JSON).content("{\"rating\":4}")).andExpect(status().isNotFound());

        // 确认 A 的数据没有被 B 改动
        assertEquals("题干", jdbcTemplate.queryForObject(
                "SELECT stem FROM question WHERE id=?", String.class, questionId));
        assertEquals("QUEUED", jdbcTemplate.queryForObject(
                "SELECT status FROM parse_task WHERE id=?", String.class, taskId));
    }

    @Test
    void malformedAndDisguisedFilesAreRejected() throws Exception {
        MockMultipartFile disguised = new MockMultipartFile(
                "file", "payload.jpg", "image/jpeg", "MZ-this-is-not-an-image".getBytes());
        mockMvc.perform(multipart("/api/files").file(disguised)
                        .header("Authorization", "Bearer " + tokenA))
                .andExpect(status().isBadRequest());

        MockMultipartFile textFile = new MockMultipartFile(
                "file", "note.jpg", "image/jpeg", "hello world".getBytes());
        mockMvc.perform(multipart("/api/files").file(textFile)
                        .header("Authorization", "Bearer " + tokenA))
                .andExpect(status().isBadRequest());
    }

    @Test
    void invalidPageRangeIsRejected() throws Exception {
        String body = objectMapper.writeValueAsString(java.util.Map.of(
                "fileId", fileId, "subject", "math_high", "pageRange", "1-999"));
        mockMvc.perform(post("/api/tasks").header("Authorization", "Bearer " + tokenA)
                        .contentType(MediaType.APPLICATION_JSON).content(body))
                .andExpect(status().isBadRequest());
    }

    @Test
    void concurrentDoubleClickCreatesSingleTask() throws Exception {
        String body = objectMapper.writeValueAsString(java.util.Map.of(
                "fileId", fileId, "subject", "math_high", "pageRange", "1-2"));
        int threads = 5;
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        CountDownLatch start = new CountDownLatch(1);
        List<MvcResult> results = Collections.synchronizedList(new ArrayList<>());

        for (int i = 0; i < threads; i++) {
            pool.submit(() -> {
                try {
                    start.await();
                    results.add(mockMvc.perform(post("/api/tasks")
                                    .header("Authorization", "Bearer " + tokenA)
                                    .contentType(MediaType.APPLICATION_JSON)
                                    .content(body))
                            .andExpect(status().isOk())
                            .andReturn());
                } catch (Exception ignored) {
                    // 失败用例由下方数量断言暴露
                }
            });
        }
        start.countDown();
        pool.shutdown();
        assertTrue(pool.awaitTermination(20, TimeUnit.SECONDS));

        Set<Long> ids = new HashSet<>();
        for (MvcResult result : results) {
            JsonNode node = objectMapper.readTree(result.getResponse().getContentAsString());
            ids.add(node.path("data").path("id").asLong());
        }
        assertEquals(threads, results.size());
        assertEquals(1, ids.size(), "并发双击必须只创建一个任务");

        Integer count = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM parse_task WHERE idempotent_key <> 'key-sec'", Integer.class);
        assertEquals(1, count);
    }

    @Test
    void outOfOrderCallbackIgnoredAndDeadLetterCarriesTraceId() throws Exception {
        String generating = callbackBody("GENERATING", 75, 0);
        assertEquals(true, postCallback(generating, "tr-sec").path("applied").asBoolean());

        String parsing = callbackBody("PARSING", 25, 0);
        assertEquals(false, postCallback(parsing, "tr-sec").path("applied").asBoolean(),
                "乱序的低阶状态必须被忽略");

        String failed = callbackBody("FAILED", 75, 0);
        assertEquals(true, postCallback(failed, "tr-dead-1").path("applied").asBoolean());

        String trace = jdbcTemplate.queryForObject(
                "SELECT trace_id FROM task_dead_letter ORDER BY id DESC LIMIT 1", String.class);
        assertEquals("tr-dead-1", trace);
    }

    @Test
    void concurrentReadLatencyStaysLow() throws Exception {
        int threads = 5;
        int rounds = 20;
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        CountDownLatch start = new CountDownLatch(1);
        List<Long> durations = Collections.synchronizedList(new ArrayList<>());

        for (int i = 0; i < threads; i++) {
            pool.submit(() -> {
                try {
                    start.await();
                    for (int round = 0; round < rounds; round++) {
                        UserContext.set(1L, "alice");
                        long begin = System.nanoTime();
                        taskService.detail(taskId);
                        resultService.analysis(taskId);
                        durations.add((System.nanoTime() - begin) / 1_000_000);
                        UserContext.clear();
                    }
                } catch (Exception ignored) {
                    // 失败由数量断言暴露
                }
            });
        }
        start.countDown();
        pool.shutdown();
        assertTrue(pool.awaitTermination(30, TimeUnit.SECONDS));

        assertEquals(threads * rounds, durations.size());
        List<Long> ordered = new ArrayList<>(durations);
        Collections.sort(ordered);
        long p50 = ordered.get((int) (ordered.size() * 0.50));
        long p95 = ordered.get(Math.min(ordered.size() - 1, (int) (ordered.size() * 0.95)));
        System.out.printf("CONCURRENT_READ P50=%dms P95=%dms samples=%d%n", p50, p95, ordered.size());
        assertTrue(p95 < 500, "P95 应低于 500ms，实测 " + p95 + "ms");
    }

    @Test
    void unauthenticatedRequestReturnsUnifiedBody() throws Exception {
        MvcResult result = mockMvc.perform(get("/api/tasks"))
                .andExpect(status().isUnauthorized())
                .andReturn();
        JsonNode node = objectMapper.readTree(result.getResponse().getContentAsString());
        assertEquals(401, node.path("code").asInt(), "未登录也必须返回统一响应体");
        assertTrue(node.hasNonNull("message"));
        assertTrue(node.has("traceId"));
    }

    @Test
    void concurrentSameStatusCallbacksApplyOnce() throws Exception {
        postCallback(callbackBody("GENERATING", 60, 0), "tr-sec");

        String terminal = callbackBody("SUCCEEDED", 100, 0);
        int threads = 5;
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        CountDownLatch start = new CountDownLatch(1);
        List<Boolean> applied = Collections.synchronizedList(new ArrayList<>());
        for (int i = 0; i < threads; i++) {
            pool.submit(() -> {
                try {
                    start.await();
                    applied.add(postCallback(terminal, "tr-sec").path("applied").asBoolean());
                } catch (Exception ignored) {
                    // 数量断言会暴露失败
                }
            });
        }
        start.countDown();
        pool.shutdown();
        assertTrue(pool.awaitTermination(20, TimeUnit.SECONDS));

        assertEquals(threads, applied.size());
        assertEquals(1, applied.stream().filter(Boolean::booleanValue).count(),
                "并发重复回调只能有一条真正推进状态");
        assertEquals("SUCCEEDED", jdbcTemplate.queryForObject(
                "SELECT status FROM parse_task WHERE id=?", String.class, taskId));
    }

    private JsonNode postCallback(String body, String traceId) throws Exception {
        String timestamp = String.valueOf(Instant.now().getEpochSecond());
        MvcResult result = mockMvc.perform(post("/internal/callback")
                        .contentType(MediaType.APPLICATION_JSON)
                        .header("X-Timestamp", timestamp)
                        .header("X-Sign", sign(timestamp, body))
                        .header("X-Trace-Id", traceId)
                        .content(body))
                .andExpect(status().isOk())
                .andReturn();
        return objectMapper.readTree(result.getResponse().getContentAsString());
    }

    private String callbackBody(String status, int progress, int retryCount) throws Exception {
        java.util.LinkedHashMap<String, Object> payload = new java.util.LinkedHashMap<>();
        payload.put("taskNo", "T-SEC-1");
        payload.put("status", status);
        payload.put("stage", status);
        payload.put("progress", progress);
        payload.put("retryCount", retryCount);
        return objectMapper.writeValueAsString(payload);
    }

    private String sign(String timestamp, String body) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret.getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
        mac.update((timestamp + "\n").getBytes(StandardCharsets.UTF_8));
        return java.util.HexFormat.of().formatHex(mac.doFinal(body.getBytes(StandardCharsets.UTF_8)));
    }
}
