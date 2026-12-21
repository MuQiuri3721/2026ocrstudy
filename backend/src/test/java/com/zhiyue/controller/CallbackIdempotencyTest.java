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

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class CallbackIdempotencyTest {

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
        jdbcTemplate.update("DELETE FROM parse_task");
        jdbcTemplate.update("DELETE FROM task_dead_letter");
        jdbcTemplate.update("""
                INSERT INTO parse_task
                (task_no, trace_id, user_id, file_id, subject, page_range, status, stage, progress,
                 retry_count, idempotent_key, pipeline_version, deleted)
                VALUES ('T-CB-1', 'tr-cb', 1, 1, 'math_high', '1-2', 'QUEUED', 'QUEUED', 0, 0, 'key-1', 'v1', 0)
                """);
    }

    @Test
    void duplicateCallbackIsIgnored() throws Exception {
        String body = callbackBody("PARSING", "PARSING", 25, 0);
        assertEquals(true, sendCallback(body).path("applied").asBoolean());
        assertEquals("PARSING", currentStatus());

        JsonNode duplicate = sendCallback(body);
        assertEquals(false, duplicate.path("applied").asBoolean());
        assertEquals("PARSING", currentStatus());
    }

    @Test
    void forwardTransitionIsApplied() throws Exception {
        sendCallback(callbackBody("PARSING", "PARSING", 25, 0));
        JsonNode later = sendCallback(callbackBody("GENERATING", "GENERATING", 75, 0));
        assertEquals(true, later.path("applied").asBoolean());
        assertEquals("GENERATING", currentStatus());
    }

    @Test
    void failedCallbackWritesDeadLetter() throws Exception {
        JsonNode result = sendCallback(callbackBody("FAILED", "GENERATING", 75, 0));
        assertEquals(true, result.path("applied").asBoolean());
        assertEquals("FAILED", currentStatus());
        Integer deadLetters = jdbcTemplate.queryForObject("SELECT COUNT(*) FROM task_dead_letter", Integer.class);
        assertEquals(1, deadLetters);
    }

    @Test
    void badSignatureIsRejected() throws Exception {
        String body = callbackBody("PARSING", "PARSING", 25, 0);
        mockMvc.perform(post("/internal/callback")
                        .contentType(MediaType.APPLICATION_JSON)
                        .header("X-Timestamp", String.valueOf(Instant.now().getEpochSecond()))
                        .header("X-Sign", "deadbeef")
                        .content(body))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void callbacksFromOldOrUnrequestedAttemptAreIgnored() throws Exception {
        jdbcTemplate.update("UPDATE parse_task SET retry_count=1 WHERE task_no='T-CB-1'");
        assertEquals(false, sendCallback(callbackBody("SUCCEEDED", "SUCCEEDED", 100, 0)).path("applied").asBoolean());
        assertEquals(false, sendCallback(callbackBody("SUCCEEDED", "SUCCEEDED", 100, 2)).path("applied").asBoolean());
        assertEquals("QUEUED", currentStatus());
        assertEquals(true, sendCallback(callbackBody("PARSING", "PARSING", 20, 1)).path("applied").asBoolean());
        assertEquals("PARSING", currentStatus());
    }

    private JsonNode sendCallback(String body) throws Exception {
        String timestamp = String.valueOf(Instant.now().getEpochSecond());
        MvcResult result = mockMvc.perform(post("/internal/callback")
                        .contentType(MediaType.APPLICATION_JSON)
                        .header("X-Timestamp", timestamp)
                        .header("X-Sign", sign(timestamp, body))
                        .content(body))
                .andExpect(status().isOk())
                .andReturn();
        return objectMapper.readTree(result.getResponse().getContentAsString());
    }

    private String callbackBody(String status, String stage, int progress, int retryCount) throws Exception {
        return objectMapper.writeValueAsString(new java.util.LinkedHashMap<>() {
            {
                put("taskNo", "T-CB-1");
                put("status", status);
                put("stage", stage);
                put("progress", progress);
                put("retryCount", retryCount);
                put("errorMsg", "FAILED".equals(status) ? "boom" : null);
            }
        });
    }

    private String currentStatus() {
        return jdbcTemplate.queryForObject("SELECT status FROM parse_task WHERE task_no='T-CB-1'", String.class);
    }

    private String sign(String timestamp, String body) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret.getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
        mac.update((timestamp + "\n").getBytes(StandardCharsets.UTF_8));
        return HexFormat.of().formatHex(mac.doFinal(body.getBytes(StandardCharsets.UTF_8)));
    }
}
