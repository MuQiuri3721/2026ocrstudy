package com.zhiyue.service;

import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.dao.EmptyResultDataAccessException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.LinkedHashMap;
import java.util.Map;

/** 回调和轮询共用的执行轮次边界；状态与结果在同一行锁、同一事务内提交。 */
@Service
public class TaskResultService {
    private final JdbcTemplate jdbcTemplate;
    private final CallbackPersistenceService persistenceService;

    public TaskResultService(JdbcTemplate jdbcTemplate, CallbackPersistenceService persistenceService) {
        this.jdbcTemplate = jdbcTemplate;
        this.persistenceService = persistenceService;
    }

    @Transactional
    public Map<String, Object> apply(String taskNo, int retryCount, String status, String stage,
                                     int progress, String error, JsonNode result, String traceId) {
        Map<String, Object> current;
        try {
            current = jdbcTemplate.queryForMap("""
                    SELECT id, user_id, status, progress, retry_count, trace_id FROM parse_task
                    WHERE task_no=? AND deleted=0 FOR UPDATE
                    """, taskNo);
        } catch (EmptyResultDataAccessException ex) {
            return Map.of("ok", false, "applied", false, "reason", "task not found");
        }
        int currentRetry = ((Number) current.get("retry_count")).intValue();
        if (retryCount != currentRetry) {
            return Map.of("ok", true, "applied", false, "reason", "unexpected retry");
        }
        String currentStatus = String.valueOf(current.get("status"));
        int currentProgress = current.get("progress") == null ? 0 : ((Number) current.get("progress")).intValue();
        if (TaskStatusMachine.FAILED.equals(currentStatus) || TaskStatusMachine.SUCCEEDED.equals(currentStatus)) {
            return Map.of("ok", true, "applied", false, "reason", "terminal status");
        }
        int newRank = TaskStatusMachine.rank(status);
        int curRank = TaskStatusMachine.rank(currentStatus);
        if (newRank < curRank || (newRank == curRank && progress <= currentProgress)) {
            return Map.of("ok", true, "applied", false, "reason", "duplicate");
        }

        boolean success = TaskStatusMachine.SUCCEEDED.equals(status) || TaskStatusMachine.PARTIAL.equals(status);
        boolean terminal = success || TaskStatusMachine.FAILED.equals(status);
        Map<String, Object> persisted = null;
        if (success && result != null && !result.isNull()) {
            persisted = persistenceService.persist(((Number) current.get("id")).longValue(),
                    ((Number) current.get("user_id")).longValue(), result);
        }
        java.sql.Timestamp nowTs = java.sql.Timestamp.valueOf(java.time.LocalDateTime.now());
        String sql = terminal
                ? "UPDATE parse_task SET status=?, stage=?, progress=?, error_msg=?, updated_at=?, finished_at=? "
                  + "WHERE task_no=? AND deleted=0 AND status=? AND retry_count=?"
                : "UPDATE parse_task SET status=?, stage=?, progress=?, error_msg=?, updated_at=? "
                  + "WHERE task_no=? AND deleted=0 AND status=? AND retry_count=?";
        int boundedProgress = Math.max(0, Math.min(100, progress));
        String errText = success ? null : truncate(error, 480);
        int rows = terminal
                ? jdbcTemplate.update(sql, status, stage, boundedProgress, errText, nowTs, nowTs, taskNo, currentStatus, currentRetry)
                : jdbcTemplate.update(sql, status, stage, boundedProgress, errText, nowTs, taskNo, currentStatus, currentRetry);
        if (TaskStatusMachine.FAILED.equals(status)) {
            jdbcTemplate.update("""
                    INSERT INTO task_dead_letter (task_id, trace_id, stage, error_stack, retry_count)
                    VALUES (?, ?, ?, ?, ?)
                    """, current.get("id"), traceId == null || traceId.isBlank() ? current.get("trace_id") : traceId,
                    stage, truncate(error, 1900), retryCount);
        }
        Map<String, Object> response = new LinkedHashMap<>();
        response.put("ok", true);
        response.put("applied", true);
        response.put("rows", rows);
        if (persisted != null) {
            response.put("persisted", persisted);
        }
        return response;
    }

    private static String truncate(String text, int max) {
        return text == null || text.length() <= max ? text : text.substring(0, max);
    }
}
