package com.zhiyue.controller;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.zhiyue.service.AiClient;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

@RestController
@RequestMapping("/internal")
public class InternalCallbackController {

    private static final Logger log = LoggerFactory.getLogger(InternalCallbackController.class);

    private final AiClient aiClient;
    private final ObjectMapper objectMapper;
    private final JdbcTemplate jdbcTemplate;

    public InternalCallbackController(AiClient aiClient, ObjectMapper objectMapper, JdbcTemplate jdbcTemplate) {
        this.aiClient = aiClient;
        this.objectMapper = objectMapper;
        this.jdbcTemplate = jdbcTemplate;
    }

    @PostMapping("/callback")
    public ResponseEntity<Map<String, Object>> callback(
            @RequestBody byte[] body,
            @RequestHeader(value = "X-Timestamp", required = false) String timestamp,
            @RequestHeader(value = "X-Sign", required = false) String sign) {

        if (!aiClient.verify(timestamp, body, sign)) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).body(Map.of("ok", false, "reason", "bad signature"));
        }

        try {
            JsonNode node = objectMapper.readTree(body);
            String taskNo = node.path("taskNo").asText();
            String status = node.path("status").asText("RUNNING");
            String stage = node.path("stage").asText(status);
            int progress = node.path("progress").asInt(0);
            String errorMsg = node.path("errorMsg").asText(null);

            if (taskNo.isBlank()) {
                return ResponseEntity.badRequest().body(Map.of("ok", false, "reason", "taskNo required"));
            }

            boolean terminal = "SUCCEEDED".equals(status) || "FAILED".equals(status);
            String sql = terminal
                    ? "UPDATE parse_task SET status=?, stage=?, progress=?, error_msg=?, updated_at=NOW(), finished_at=NOW() "
                      + "WHERE task_no=? AND deleted=0 AND status<>'SUCCEEDED'"
                    : "UPDATE parse_task SET status=?, stage=?, progress=?, error_msg=?, updated_at=NOW() "
                      + "WHERE task_no=? AND deleted=0 AND status<>'SUCCEEDED'";
            int rows = jdbcTemplate.update(sql, status, stage, progress, errorMsg, taskNo);
            log.info("callback applied: task={} status={} rows={}", taskNo, status, rows);
            return ResponseEntity.ok(Map.of("ok", true, "rows", rows));
        } catch (Exception ex) {
            log.error("callback failed", ex);
            return ResponseEntity.status(HttpStatus.BAD_REQUEST).body(Map.of("ok", false, "reason", ex.getMessage()));
        }
    }
}
