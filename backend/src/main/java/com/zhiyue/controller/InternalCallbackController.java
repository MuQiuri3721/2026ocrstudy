package com.zhiyue.controller;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.zhiyue.service.AiClient;
import com.zhiyue.service.CallbackPersistenceService;
import com.zhiyue.service.TaskStatusMachine;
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

import java.util.LinkedHashMap;
import java.util.Map;

@RestController
@RequestMapping("/internal")
public class InternalCallbackController {

    private static final Logger log = LoggerFactory.getLogger(InternalCallbackController.class);

    private final AiClient aiClient;
    private final ObjectMapper objectMapper;
    private final JdbcTemplate jdbcTemplate;
    private final CallbackPersistenceService persistenceService;

    public InternalCallbackController(AiClient aiClient, ObjectMapper objectMapper, JdbcTemplate jdbcTemplate,
                                      CallbackPersistenceService persistenceService) {
        this.aiClient = aiClient;
        this.objectMapper = objectMapper;
        this.jdbcTemplate = jdbcTemplate;
        this.persistenceService = persistenceService;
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

            Map<String, Object> current;
            try {
                current = jdbcTemplate.queryForMap(
                        "SELECT id, user_id, status, stage, progress, retry_count, trace_id FROM parse_task WHERE task_no=? AND deleted=0", taskNo);
            } catch (Exception notFound) {
                return ResponseEntity.status(HttpStatus.NOT_FOUND).body(Map.of("ok", false, "reason", "task not found"));
            }

            String currentStatus = String.valueOf(current.get("status"));
            String currentStage = String.valueOf(current.get("stage"));
            int currentProgress = ((Number) current.get("progress")).intValue();
            int currentRetry = ((Number) current.get("retry_count")).intValue();

            // 幂等去重：taskNo + stage + retry_count；同轮次内状态只能前进，不能回退或重放
            if (payloadRetry < currentRetry) {
                return ResponseEntity.ok(Map.of("ok", true, "applied", false, "reason", "stale retry"));
            }
            if (payloadRetry == currentRetry
                    && TaskStatusMachine.rank(status) <= TaskStatusMachine.rank(currentStatus)) {
                return ResponseEntity.ok(Map.of("ok", true, "applied", false, "reason", "duplicate"));
            }

            boolean terminal = TaskStatusMachine.SUCCEEDED.equals(status)
                    || TaskStatusMachine.FAILED.equals(status)
                    || TaskStatusMachine.PARTIAL.equals(status);
            // 条件更新就是原子抢占：并发重复回调里只有一条能把状态推过去，其余拿到 rows=0 直接放行不落库
            String sql = terminal
                    ? "UPDATE parse_task SET status=?, stage=?, progress=?, error_msg=?, updated_at=NOW(), finished_at=NOW() "
                      + "WHERE task_no=? AND deleted=0 AND status=? AND retry_count=?"
                    : "UPDATE parse_task SET status=?, stage=?, progress=?, error_msg=?, updated_at=NOW() "
                      + "WHERE task_no=? AND deleted=0 AND status=? AND retry_count=?";
            int rows = jdbcTemplate.update(sql, status, stage, progress, errorMsg, taskNo, currentStatus, currentRetry);
            if (rows == 0) {
                return ResponseEntity.ok(Map.of("ok", true, "applied", false, "reason", "concurrent"));
            }

            Map<String, Object> persisted = null;
            if ((TaskStatusMachine.SUCCEEDED.equals(status) || TaskStatusMachine.PARTIAL.equals(status))
                    && node.hasNonNull("result")) {
                long userId = ((Number) current.get("user_id")).longValue();
                try {
                    persisted = persistenceService.persist(((Number) current.get("id")).longValue(), userId, node.get("result"));
                } catch (Exception persistError) {
                    // 落库失败要把状态退回去，否则 Python 重试时会被判成 duplicate，结果永久丢失
                    jdbcTemplate.update("""
                            UPDATE parse_task SET status=?, stage=?, progress=?, error_msg=NULL, finished_at=NULL
                            WHERE task_no=? AND deleted=0
                            """, currentStatus, currentStage, currentProgress, taskNo);
                    throw persistError;
                }
            }

            if (TaskStatusMachine.FAILED.equals(status)) {
                String effectiveTrace = traceId != null && !traceId.isBlank()
                        ? traceId
                        : String.valueOf(current.get("trace_id"));
                jdbcTemplate.update("""
                        INSERT INTO task_dead_letter (task_id, trace_id, stage, error_stack, retry_count)
                        VALUES (?, ?, ?, ?, ?)
                        """, current.get("id"), effectiveTrace, stage, truncate(errorMsg, 1900), payloadRetry);
            }

            log.info("callback applied: task={} status={} retry={} rows={} persisted={}",
                    taskNo, status, payloadRetry, rows, persisted);
            Map<String, Object> response = new LinkedHashMap<>();
            response.put("ok", true);
            response.put("applied", true);
            response.put("rows", rows);
            if (persisted != null) {
                response.put("persisted", persisted);
            }
            return ResponseEntity.ok(response);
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
