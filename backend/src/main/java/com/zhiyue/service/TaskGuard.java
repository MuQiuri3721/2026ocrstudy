package com.zhiyue.service;

import com.zhiyue.common.UserContext;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

import java.sql.Timestamp;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;

@Component
@ConditionalOnProperty(name = "app.task-guard.enabled", havingValue = "true", matchIfMissing = true)
public class TaskGuard {

    private static final Logger log = LoggerFactory.getLogger(TaskGuard.class);

    /** 卡在中间态超过 10 分钟的任务判定为超时失败。时间在 Java 侧计算，H2 / MySQL 通用。 */
    private static final String STALE_SQL = """
            SELECT id, task_no, status, trace_id FROM parse_task
            WHERE deleted = 0
              AND status IN ('QUEUED','PARSING','RETRIEVING','GENERATING')
              AND updated_at < ?
            """;

    /** 失败任务自动重试：最多 3 次，两次之间至少间隔 2 分钟。 */
    private static final String RETRY_SQL = """
            SELECT id, user_id, task_no, retry_count FROM parse_task
            WHERE deleted = 0
              AND status = 'FAILED'
              AND retry_count < 3
              AND updated_at < ?
            """;

    private final JdbcTemplate jdbcTemplate;
    private final TaskService taskService;

    public TaskGuard(JdbcTemplate jdbcTemplate, TaskService taskService) {
        this.jdbcTemplate = jdbcTemplate;
        this.taskService = taskService;
    }

    @Scheduled(fixedDelay = 60_000, initialDelay = 30_000)
    public void failStaleTasks() {
        Timestamp cutoff = Timestamp.valueOf(LocalDateTime.now().minusMinutes(10));
        List<Map<String, Object>> stale = jdbcTemplate.queryForList(STALE_SQL, cutoff);
        for (Map<String, Object> row : stale) {
            Long id = ((Number) row.get("id")).longValue();
            String taskNo = String.valueOf(row.get("task_no"));
            String status = String.valueOf(row.get("status"));

            Timestamp nowTs = Timestamp.valueOf(LocalDateTime.now());
            int updated = jdbcTemplate.update("""
                    UPDATE parse_task
                    SET status='FAILED', stage=?, progress=progress,
                        error_msg='任务超时，可重新发起', updated_at=?, finished_at=?
                    WHERE id=? AND deleted=0 AND status=? AND updated_at < ?
                    """, status, nowTs, nowTs, id, status, cutoff);

            if (updated > 0) {
                insertDeadLetter(id, row.get("trace_id"), status, "timeout guard: stale task", 0);
                log.warn("stale task marked FAILED: {} ({})", taskNo, status);
            }
        }
    }

    @Scheduled(fixedDelay = 60_000, initialDelay = 45_000)
    public void retryFailedTasks() {
        Timestamp cutoff = Timestamp.valueOf(LocalDateTime.now().minusMinutes(2));
        List<Map<String, Object>> failed = jdbcTemplate.queryForList(RETRY_SQL, cutoff);
        for (Map<String, Object> row : failed) {
            Long id = ((Number) row.get("id")).longValue();
            Long userId = row.get("user_id") == null ? null : ((Number) row.get("user_id")).longValue();
            String taskNo = String.valueOf(row.get("task_no"));
            int retryCount = row.get("retry_count") == null ? 0 : ((Number) row.get("retry_count")).intValue();

            if (userId == null) {
                log.warn("auto retry skipped (no owner): {}", taskNo);
                continue;
            }
            UserContext.set(userId, "system");
            try {
                taskService.retry(id);
                log.info("auto retried task {} (was attempt {}, next {})", taskNo, retryCount, retryCount + 1);
            } catch (RuntimeException ex) {
                log.warn("auto retry failed for {}: {}", taskNo, ex.getMessage());
                if (retryCount + 1 >= 3) {
                    insertDeadLetter(id, null, "AUTO_RETRY", ex.getMessage(), retryCount + 1);
                }
            } finally {
                UserContext.clear();
            }
        }
    }

    private void insertDeadLetter(Long taskId, Object traceId, String stage, String error, int retryCount) {
        try {
            jdbcTemplate.update("""
                    INSERT INTO task_dead_letter (task_id, trace_id, stage, error_stack, retry_count)
                    VALUES (?, ?, ?, ?, ?)
                    """, taskId, traceId, stage, error == null ? null : error.substring(0, Math.min(error.length(), 480)),
                    retryCount);
        } catch (RuntimeException ex) {
            log.warn("dead letter insert failed for task {}: {}", taskId, ex.getMessage());
        }
    }
}
