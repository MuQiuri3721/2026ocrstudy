package com.zhiyue.controller;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.zhiyue.service.AiClient;
import com.zhiyue.service.TaskResultService;
import com.zhiyue.service.TaskStatusMachine;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.LinkedHashMap;
import java.util.Map;

@RestController
@RequestMapping("/internal")
public class InternalCallbackController {

    private static final Logger log = LoggerFactory.getLogger(InternalCallbackController.class);

    private final AiClient aiClient;
    private final ObjectMapper objectMapper;
    private final TaskResultService resultService;

    public InternalCallbackController(AiClient aiClient, ObjectMapper objectMapper, TaskResultService resultService) {
        this.aiClient = aiClient;
        this.objectMapper = objectMapper;
        this.resultService = resultService;
    }

    @PostMapping("/callback")
    public ResponseEntity<Map<String, Object>> callback(
            @RequestBody byte[] body,
            @RequestHeader(value = "X-Timestamp", required = false) String timestamp,
            @RequestHeader(value = "X-Sign", required = false) String sign,
            @RequestHeader(value = "X-Trace-Id", required = false) String traceId) {

        if (!aiClient.verify(timestamp, body, sign)) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).body(Map.of("ok", false, "reason", "bad signature"));
        }

        try {
            JsonNode node = objectMapper.readTree(body);
            String taskNo = node.path("taskNo").asText();
            String status = node.path("status").asText("RUNNING");
            String stage = node.path("stage").asText(status);
            int progress = node.path("progress").asInt(0);
            int payloadRetry = node.path("retryCount").asInt(0);
            String errorMsg = node.hasNonNull("errorMsg") ? truncate(node.get("errorMsg").asText(), 480) : null;

            if (taskNo.isBlank()) {
                return ResponseEntity.badRequest().body(Map.of("ok", false, "reason", "taskNo required"));
            }
            if (!TaskStatusMachine.ALL.contains(status)) {
                return ResponseEntity.badRequest().body(Map.of("ok", false, "reason", "unknown status"));
            }

            Map<String, Object> response = resultService.apply(taskNo, payloadRetry, status, stage, progress,
                    errorMsg, node.get("result"), traceId);
            if (Boolean.FALSE.equals(response.get("ok"))) {
                return ResponseEntity.status(HttpStatus.NOT_FOUND).body(response);
            }
            return ResponseEntity.ok(response);
        } catch (com.fasterxml.jackson.core.JsonProcessingException ex) {
            log.warn("malformed callback json: {}", ex.getOriginalMessage());
            return ResponseEntity.badRequest().body(Map.of("ok", false, "reason", "invalid json"));
        } catch (Exception ex) {
            log.error("callback failed", ex);
            Map<String, Object> err = new LinkedHashMap<>();
            err.put("ok", false);
            err.put("reason", ex.getMessage() != null ? ex.getMessage() : ex.getClass().getSimpleName());
            // 内部错误必须用 5xx：Python 侧只在 >=500 时重试，400 会被当成「拒绝」直接丢弃结果
            return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR).body(err);
        }
    }

    private static String truncate(String value, int max) {
        if (value == null || value.length() <= max) {
            return value;
        }
        return value.substring(0, max);
    }
}
