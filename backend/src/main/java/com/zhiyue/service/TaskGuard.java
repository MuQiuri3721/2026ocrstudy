package com.zhiyue.service;

import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

import java.util.List;
import java.util.Map;

@Component
@ConditionalOnProperty(name = "app.task-guard.enabled", havingValue = "true", matchIfMissing = true)
public class TaskGuard {

    private static final Logger log = LoggerFactory.getLogger(TaskGuard.class);

    private static final String STALE_SQL = """
            SELECT id, task_no, status, trace_id FROM parse_task
            WHERE deleted = 0
              AND status IN ('QUEUED','PARSING','RETRIEVING','GENERATING')
              AND updated_at < DATE_SUB(NOW(), INTERVAL 10 MINUTE)
            """;

    private final JdbcTemplate jdbcTemplate;

    public TaskGuard(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @Scheduled(fixedDelay = 60_000, initialDelay = 30_000)
    public void failStaleTasks() {
        List<Map<String, Object>> stale = jdbcTemplate.queryForList(STALE_SQL);
        for (Map<String, Object> row : stale) {
            Long id = ((Number) row.get("id")).longValue();
            String taskNo = String.valueOf(row.get("task_no"));
            String status = String.valueOf(row.get("status"));

            jdbcTemplate.update("""
                    UPDATE parse_task
                    SET status='FAILED', stage=?, progress=progress,
                        error_msg='任务超时，可重新发起', updated_at=NOW(), finished_at=NOW()
                    WHERE id=? AND deleted=0
                    """, status, id);

            jdbcTemplate.update("""
                    INSERT INTO task_dead_letter (task_id, trace_id, stage, error_stack, retry_count)
                    VALUES (?, ?, ?, ?, 0)
                    """, id, row.get("trace_id"), status, "timeout guard: stale task");
            log.warn("stale task marked FAILED: {} ({})", taskNo, status);
        }
    }
}
