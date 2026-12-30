package com.zhiyue.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.conditions.update.LambdaUpdateWrapper;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.zhiyue.common.BizException;
import com.zhiyue.dto.PageView;
import com.zhiyue.dto.TaskDetailResponse;
import com.zhiyue.dto.TaskResponse;
import com.zhiyue.entity.DocPage;
import com.zhiyue.entity.FileRecord;
import com.zhiyue.entity.ParseTask;
import com.zhiyue.mapper.DocPageMapper;
import com.zhiyue.mapper.FileRecordMapper;
import com.zhiyue.mapper.ParseTaskMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ThreadLocalRandom;

@Service
public class TaskService {

    private static final DateTimeFormatter TASK_NO_FORMAT = DateTimeFormatter.ofPattern("yyyyMMddHHmmss");
    private static final String PIPELINE_VERSION = "v1";
    private static final String DEFAULT_PAGE_RANGE = "1-10";
    private static final java.util.regex.Pattern PAGE_RANGE_PATTERN =
            java.util.regex.Pattern.compile("^\\d{1,2}(\\s*-\\s*\\d{1,2})?(\\s*,\\s*\\d{1,2}(\\s*-\\s*\\d{1,2})?)*$");
    private static final Logger log = LoggerFactory.getLogger(TaskService.class);
    private static final Set<String> INTERMEDIATE = Set.of(
            TaskStatusMachine.QUEUED, TaskStatusMachine.PARSING,
            TaskStatusMachine.RETRIEVING, TaskStatusMachine.GENERATING);
    private static final Set<String> TERMINAL = Set.of(
            TaskStatusMachine.SUCCEEDED, TaskStatusMachine.PARTIAL, TaskStatusMachine.FAILED);

    private final ParseTaskMapper taskMapper;
    private final DocPageMapper docPageMapper;
    private final FileRecordMapper fileRecordMapper;
    private final StorageService storageService;
    private final AiClient aiClient;
    private final JdbcTemplate jdbcTemplate;
    private final SubjectService subjectService;
    private final TaskResultService resultService;
    private final ObjectMapper objectMapper;
    /** 分段锁：同一幂等键的并发创建串行化，避免双击产生重复任务 */
    private final Object[] createLocks = new Object[64];

    public TaskService(ParseTaskMapper taskMapper,
                       DocPageMapper docPageMapper,
                       FileRecordMapper fileRecordMapper,
                       StorageService storageService,
                       AiClient aiClient,
                       JdbcTemplate jdbcTemplate,
                       SubjectService subjectService,
                       TaskResultService resultService,
                       ObjectMapper objectMapper) {
        this.taskMapper = taskMapper;
        this.docPageMapper = docPageMapper;
        this.fileRecordMapper = fileRecordMapper;
        this.storageService = storageService;
        this.aiClient = aiClient;
        this.jdbcTemplate = jdbcTemplate;
        this.subjectService = subjectService;
        this.resultService = resultService;
        this.objectMapper = objectMapper;
        for (int i = 0; i < createLocks.length; i++) {
            createLocks[i] = new Object();
        }
    }

    public TaskResponse create(Long userId, Long fileId, String subject, String pageRange) {
        return create(userId, fileId, subject, pageRange, null);
    }

    public TaskResponse create(Long userId, Long fileId, String subject, String pageRange, String parseMode) {
        subjectService.requireEnabled(subject);
        FileRecord file = storageService.requireOwned(fileId);
        String range = normalizeAndValidatePageRange(pageRange);
        // 产品主打手写卷：未指定档位时默认精档；显式传 fast 才降档
        boolean precise = parseMode == null || parseMode.isBlank() || !"fast".equalsIgnoreCase(parseMode.trim());
        String pipelineVersion = precise ? PIPELINE_VERSION + "-precise" : PIPELINE_VERSION;
        String idempotentKey = sha256Hex(String.join(":",
                file.getSha256(), String.valueOf(userId), subject, range, pipelineVersion));

        Object lock = createLocks[(idempotentKey.hashCode() & 0x7fffffff) % createLocks.length];
        synchronized (lock) {
            ParseTask existing = taskMapper.selectOne(new LambdaQueryWrapper<ParseTask>()
                    .eq(ParseTask::getIdempotentKey, idempotentKey)
                    .ne(ParseTask::getStatus, TaskStatusMachine.FAILED)
                    .orderByDesc(ParseTask::getId)
                    .last("limit 1"));
            if (existing != null) {
                return toResponse(existing);
            }

            ParseTask task = new ParseTask();
            task.setTaskNo(newTaskNo());
            task.setTraceId(MDC.get("traceId"));
            task.setUserId(userId);
            task.setFileId(fileId);
            task.setSubject(subject);
            task.setPageRange(range);
            task.setStatus(TaskStatusMachine.CREATED);
            task.setStage(TaskStatusMachine.CREATED);
            task.setProgress(0);
            task.setRetryCount(0);
            task.setIdempotentKey(idempotentKey);
            task.setPipelineVersion(pipelineVersion);
            taskMapper.insert(task);

            try {
                dispatch(task, file, "full");
            } catch (BizException ex) {
                markFailed(task, ex.getMessage());
                throw ex;
            }

            // 仅当任务仍在 CREATED 时才推进到 QUEUED，避免覆盖快速回调已写入的 PARSING/SUCCEEDED
            LambdaUpdateWrapper<ParseTask> toQueued = new LambdaUpdateWrapper<ParseTask>()
                    .eq(ParseTask::getId, task.getId())
                    .eq(ParseTask::getStatus, TaskStatusMachine.CREATED)
                    .set(ParseTask::getStatus, TaskStatusMachine.QUEUED)
                    .set(ParseTask::getStage, TaskStatusMachine.QUEUED)
                    .set(ParseTask::getProgress, 0)
                    .set(ParseTask::getUpdatedAt, LocalDateTime.now());
            if (taskMapper.update(null, toQueued) > 0) {
                task.setStatus(TaskStatusMachine.QUEUED);
                task.setStage(TaskStatusMachine.QUEUED);
                task.setProgress(0);
            }
            return toResponse(task);
        }
    }

    static String normalizeAndValidatePageRange(String pageRange) {
        if (pageRange == null || pageRange.isBlank()) {
            return DEFAULT_PAGE_RANGE;
        }
        String normalized = pageRange.trim()
                .replace('—', '-')
                .replace('–', '-')
                .replace('－', '-')
                .replace('，', ',');
        if (!PAGE_RANGE_PATTERN.matcher(normalized).matches()) {
            throw new BizException(400, "页码范围无效：请输入如 1-4 或 1,3（1–50 页，且起始页 ≤ 结束页）");
        }
        for (String part : normalized.split(",")) {
            String[] bounds = part.trim().split("-");
            int start = Integer.parseInt(bounds[0].trim());
            int end = bounds.length > 1 ? Integer.parseInt(bounds[1].trim()) : start;
            if (start < 1 || end > 50 || start > end) {
                throw new BizException(400, "页码范围「" + part.trim() + "」无效：需满足 1 ≤ 起始页 ≤ 结束页 ≤ 50");
            }
        }
        String compact = normalized.replaceAll("\\s+", "");
        if (compact.length() > 32) {
            throw new BizException(400, "页码范围表达式过长（最多 32 个字符）");
        }
        return compact;
    }

    public Page<TaskResponse> list(int page, int size, String status, String subject) {
        Page<ParseTask> query = new Page<>(page, size);
        LambdaQueryWrapper<ParseTask> wrapper = new LambdaQueryWrapper<ParseTask>()
                .orderByDesc(ParseTask::getId);
        if (status != null && !status.isBlank()) {
            wrapper.eq(ParseTask::getStatus, status);
        }
        if (subject != null && !subject.isBlank()) {
            wrapper.eq(ParseTask::getSubject, subject);
        }
        Page<ParseTask> result = taskMapper.selectPage(query, wrapper);
        Page<TaskResponse> response = new Page<>(result.getCurrent(), result.getSize(), result.getTotal());
        response.setRecords(toResponses(result.getRecords()));
        return response;
    }

    /** 列表批量装配：题目计数与文件名各一次查询，避免每条任务 2 次额外查库（N+1）。 */
    private List<TaskResponse> toResponses(List<ParseTask> tasks) {
        if (tasks.isEmpty()) {
            return List.of();
        }
        Map<Long, int[]> counts = new HashMap<>();
        StringBuilder placeholders = new StringBuilder();
        Object[] ids = new Object[tasks.size()];
        for (int i = 0; i < tasks.size(); i++) {
            placeholders.append(i == 0 ? "?" : ",?");
            ids[i] = tasks.get(i).getId();
        }
        jdbcTemplate.query("""
                SELECT task_id,
                       COUNT(*) AS total,
                       COALESCE(SUM(CASE WHEN mark_type IN ('wrong','half') THEN 1 ELSE 0 END), 0) AS wrong
                FROM question WHERE task_id IN (%s) GROUP BY task_id
                """.formatted(placeholders), rs -> {
            counts.put(rs.getLong("task_id"), new int[]{rs.getInt("total"), rs.getInt("wrong")});
        }, ids);

        Set<Long> fileIds = new java.util.HashSet<>();
        for (ParseTask task : tasks) {
            if (task.getFileId() != null) {
                fileIds.add(task.getFileId());
            }
        }
        Map<Long, String> fileNames = new HashMap<>();
        if (!fileIds.isEmpty()) {
            for (FileRecord file : fileRecordMapper.selectBatchIds(fileIds)) {
                fileNames.put(file.getId(), file.getOriginalName());
            }
        }
        return tasks.stream().map(task -> {
            int[] c = counts.getOrDefault(task.getId(), new int[]{0, 0});
            return new TaskResponse(task.getId(), task.getTaskNo(), task.getStatus(), task.getStage(),
                    task.getProgress(), task.getFileId(), task.getSubject(), task.getPageRange(),
                    task.getErrorMsg(), task.getCreatedAt(), fileNames.get(task.getFileId()), c[0], c[1]);
        }).toList();
    }

    public TaskDetailResponse detail(Long id) {
        ParseTask task = requireTask(id);
        reconcileIfStale(task);
        List<PageView> pages = docPageMapper.selectList(new LambdaQueryWrapper<DocPage>()
                        .eq(DocPage::getTaskId, id)
                        .orderByAsc(DocPage::getPageNo))
                .stream()
                .map(p -> new PageView(p.getPageNo(), p.getRawImagePath(), p.getProcessedImagePath(),
                        p.getLayoutType(), p.getRawWidth(), p.getRawHeight(),
                        p.getProcessedWidth(), p.getProcessedHeight(),
                        p.getAvgConfidence() == null ? null : p.getAvgConfidence().doubleValue()))
                .toList();
        int[] counts = counts(task.getId());
        return new TaskDetailResponse(task.getId(), task.getTaskNo(), task.getStatus(), task.getStage(),
                task.getProgress(), task.getFileId(), task.getSubject(), task.getPageRange(),
                task.getErrorMsg(), task.getRetryCount(), task.getCreatedAt(), task.getUpdatedAt(),
                task.getFinishedAt(), pages, fileName(task), counts[0], counts[1]);
    }

    /**
     * 回调丢失兜底：中间态超过 10 秒未更新时，主动向 AI 查询一次状态。
     * AI 侧终态携带 result 时先幂等落库，再同步状态，避免“显示成功但没有数据”。
     */
    private void reconcileIfStale(ParseTask task) {
        if (!INTERMEDIATE.contains(task.getStatus())) {
            return;
        }
        LocalDateTime updatedAt = task.getUpdatedAt();
        if (updatedAt != null && updatedAt.isAfter(LocalDateTime.now().minusSeconds(10))) {
            return;
        }
        Map<String, Object> remote = aiClient.queryTask(task.getTaskNo(), task.getTraceId());
        if (remote == null || remote.get("status") == null) {
            return;
        }
        int expectedRetry = task.getRetryCount() == null ? 0 : task.getRetryCount();
        int remoteRetry = remote.get("retryCount") instanceof Number number ? number.intValue() : 0;
        if (remoteRetry != expectedRetry) {
            return;
        }
        String remoteStatus = String.valueOf(remote.get("status"));
        if (!TaskStatusMachine.ALL.contains(remoteStatus)) {
            return;
        }
        Object result = remote.get("result");
        if ((TaskStatusMachine.SUCCEEDED.equals(remoteStatus) || TaskStatusMachine.PARTIAL.equals(remoteStatus))
                && result == null) {
            return;
        }
        int progress = remote.get("progress") instanceof Number number ? number.intValue() : task.getProgress();
        String stage = remote.get("stage") == null ? remoteStatus : String.valueOf(remote.get("stage"));
        String error = remote.get("errorMsg") == null ? null : String.valueOf(remote.get("errorMsg"));
        try {
            Map<String, Object> applied = resultService.apply(task.getTaskNo(), expectedRetry, remoteStatus, stage,
                    progress, error, result == null ? null : objectMapper.valueToTree(result), task.getTraceId());
            if (Boolean.TRUE.equals(applied.get("applied"))) {
                task.setStatus(remoteStatus);
                task.setStage(stage);
                task.setProgress(Math.max(0, Math.min(100, progress)));
                task.setErrorMsg(TaskStatusMachine.FAILED.equals(remoteStatus) ? error : null);
                task.setUpdatedAt(LocalDateTime.now());
                if (TERMINAL.contains(remoteStatus)) {
                    task.setFinishedAt(LocalDateTime.now());
                }
            }
        } catch (Exception ex) {
            log.warn("reconcile failed task={} retry={}", task.getTaskNo(), expectedRetry, ex);
        }
    }

    public TaskResponse retry(Long id) {
        ParseTask task = requireTask(id);
        String status = task.getStatus();
        String mode;
        if (TaskStatusMachine.FAILED.equals(status)) {
            mode = "full";
        } else if (TaskStatusMachine.PARTIAL.equals(status)) {
            mode = "agent_only";
        } else {
            throw new BizException("仅 FAILED 或 PARTIAL 任务可重试");
        }
        TaskStatusMachine.assertTransit(status, TaskStatusMachine.QUEUED);

        FileRecord file = storageService.requireOwned(task.getFileId());
        int retryCount = task.getRetryCount() == null ? 0 : task.getRetryCount();
        applyStatus(task, TaskStatusMachine.QUEUED, TaskStatusMachine.QUEUED, 0, retryCount + 1, true);

        try {
            dispatch(task, file, mode);
        } catch (BizException ex) {
            markFailed(task, ex.getMessage());
            throw ex;
        }
        return toResponse(task);
    }

    public TaskResponse reanalyze(Long id) {
        ParseTask task = requireTask(id);
        String status = task.getStatus();
        if (!TaskStatusMachine.SUCCEEDED.equals(status) && !TaskStatusMachine.PARTIAL.equals(status)) {
            throw new BizException("仅 SUCCEEDED 或 PARTIAL 任务可重新归因");
        }
        TaskStatusMachine.assertTransit(status, TaskStatusMachine.RETRIEVING);

        FileRecord file = storageService.requireOwned(task.getFileId());
        int retryCount = task.getRetryCount() == null ? 0 : task.getRetryCount();
        int previousProgress = task.getProgress() == null ? 0 : task.getProgress();
        applyStatus(task, TaskStatusMachine.RETRIEVING, TaskStatusMachine.RETRIEVING, 50,
                retryCount + 1, true);

        try {
            dispatch(task, file, "agent_only");
        } catch (BizException ex) {
            // 重新归因失败时恢复原有状态，避免把一次可用的结果降级为 FAILED。
            // 这里绕过状态机断言：RETRIEVING -> SUCCEEDED 不是合法迁移，但回滚必须允许。
            LambdaUpdateWrapper<ParseTask> restore = new LambdaUpdateWrapper<ParseTask>()
                    .eq(ParseTask::getId, task.getId())
                    .eq(ParseTask::getRetryCount, retryCount + 1)
                    .eq(ParseTask::getStatus, TaskStatusMachine.RETRIEVING)
                    .set(ParseTask::getStatus, status)
                    .set(ParseTask::getStage, status)
                    .set(ParseTask::getProgress, previousProgress)
                    .set(ParseTask::getUpdatedAt, LocalDateTime.now());
            taskMapper.update(null, restore);
            task.setStatus(status);
            task.setStage(status);
            throw ex;
        }
        return toResponse(task);
    }

    @Transactional(rollbackFor = Exception.class)
    public void delete(Long id) {
        ParseTask task = requireTask(id);
        long userId = task.getUserId() == null ? 0L : task.getUserId();
        long taskId = task.getId();
        // 删除前先记录本卷触及的全部知识点，删除后按剩余有效试卷回算或清理孤儿 mastery，避免看板残留幽灵掌握度
        Set<String> affectedKps = new java.util.LinkedHashSet<>();
        affectedKps.addAll(jdbcTemplate.queryForList("""
                SELECT DISTINCT qk.kp_code
                FROM question_kp qk
                JOIN question q ON q.id = qk.question_id AND q.user_id = qk.user_id
                WHERE qk.user_id = ? AND q.task_id = ?
                """, String.class, userId, taskId));
        affectedKps.addAll(jdbcTemplate.queryForList(
                "SELECT DISTINCT kp_code FROM mastery_snapshot WHERE user_id = ? AND task_id = ?",
                String.class, userId, taskId));

        // 级联清理：题目及其子表、页面、分析结果、掌握度快照都指向任务，不删会变成孤儿数据并被统计进去
        jdbcTemplate.update("DELETE FROM socratic_message WHERE user_id=? AND question_id IN "
                + "(SELECT id FROM question WHERE user_id=? AND task_id=?)", userId, userId, taskId);
        jdbcTemplate.update("DELETE FROM review_item WHERE user_id=? AND question_id IN "
                + "(SELECT id FROM question WHERE user_id=? AND task_id=?)", userId, userId, taskId);
        jdbcTemplate.update("DELETE FROM question_analysis WHERE user_id=? AND task_id=?", userId, taskId);
        jdbcTemplate.update("DELETE FROM question_kp WHERE user_id=? AND question_id IN "
                + "(SELECT id FROM question WHERE user_id=? AND task_id=?)", userId, userId, taskId);
        jdbcTemplate.update("DELETE FROM variant_question WHERE user_id=? AND task_id=?", userId, taskId);
        jdbcTemplate.update("DELETE FROM question WHERE user_id=? AND task_id=?", userId, taskId);
        jdbcTemplate.update("DELETE FROM doc_page WHERE user_id=? AND task_id=?", userId, taskId);
        jdbcTemplate.update("DELETE FROM analysis_result WHERE user_id=? AND task_id=?", userId, taskId);
        jdbcTemplate.update("DELETE FROM mastery_snapshot WHERE user_id=? AND task_id=?", userId, taskId);
        taskMapper.deleteById(taskId);

        reconcileMasteryAfterTaskDelete(userId, affectedKps);
    }

    private void reconcileMasteryAfterTaskDelete(long userId, Set<String> affectedKps) {
        if (affectedKps == null || affectedKps.isEmpty()) {
            return;
        }
        LocalDateTime now = LocalDateTime.now();
        for (String kpCode : affectedKps) {
            if (kpCode == null || kpCode.isBlank()) {
                continue;
            }
            List<Map<String, Object>> remainingSnapshots = jdbcTemplate.queryForList("""
                    SELECT s.mastery_after
                    FROM mastery_snapshot s
                    LEFT JOIN parse_task t ON t.id = s.task_id AND t.user_id = s.user_id
                    WHERE s.user_id = ? AND s.kp_code = ?
                      AND (s.task_id IS NULL OR t.deleted = 0)
                    ORDER BY s.created_at DESC, s.id DESC
                    """, userId, kpCode);
            if (!remainingSnapshots.isEmpty()) {
                Object latestObj = remainingSnapshots.get(0).get("mastery_after");
                double latestScore = latestObj instanceof Number n ? n.doubleValue() : 0.5;
                double evidence = Math.round(remainingSnapshots.size() * 0.6 * 100.0) / 100.0;
                String status = evidence >= 2.0 ? "sufficient" : "insufficient";
                jdbcTemplate.update("""
                        UPDATE mastery
                        SET score = ?, evidence = ?, evidence_status = ?, updated_at = ?
                        WHERE user_id = ? AND kp_code = ?
                        """,
                        java.math.BigDecimal.valueOf(latestScore).setScale(3, java.math.RoundingMode.HALF_UP),
                        java.math.BigDecimal.valueOf(evidence).setScale(2, java.math.RoundingMode.HALF_UP),
                        status, now, userId, kpCode);
                continue;
            }
            Integer remainingQuestions = jdbcTemplate.queryForObject("""
                    SELECT COUNT(*)
                    FROM question_kp qk
                    JOIN question q ON q.id = qk.question_id AND q.user_id = qk.user_id
                    JOIN parse_task t ON t.id = q.task_id AND t.user_id = q.user_id AND t.deleted = 0
                    WHERE qk.user_id = ? AND qk.kp_code = ?
                    """, Integer.class, userId, kpCode);
            if (remainingQuestions == null || remainingQuestions == 0) {
                jdbcTemplate.update("DELETE FROM mastery WHERE user_id = ? AND kp_code = ?", userId, kpCode);
            }
        }
    }

    private void dispatch(ParseTask task, FileRecord file, String mode) {
        Map<String, Object> payload = new HashMap<>();
        payload.put("mode", mode);
        payload.put("taskNo", task.getTaskNo());
        payload.put("traceId", task.getTraceId());
        payload.put("userId", task.getUserId());
        payload.put("fileId", task.getFileId());
        payload.put("filePath", "uploads/" + file.getStoragePath());
        payload.put("subject", task.getSubject());
        payload.put("pageRange", task.getPageRange());
        payload.put("parseMode", String.valueOf(task.getPipelineVersion()).endsWith("-precise") ? "precise" : "fast");
        payload.put("retryCount", task.getRetryCount());
        if ("agent_only".equals(mode)) {
            attachProofreadContext(task.getId(), payload);
        }
        aiClient.submit(payload, mode);
    }

    private void attachProofreadContext(Long taskId, Map<String, Object> payload) {
        List<DocPage> pageRows = docPageMapper.selectList(new LambdaQueryWrapper<DocPage>()
                .eq(DocPage::getTaskId, taskId)
                .orderByAsc(DocPage::getPageNo));
        Map<Long, Integer> pageIdToNo = new HashMap<>();
        List<Map<String, Object>> pagesPayload = new java.util.ArrayList<>();
        for (DocPage p : pageRows) {
            pageIdToNo.put(p.getId(), p.getPageNo());
            Map<String, Object> pageItem = new HashMap<>();
            pageItem.put("pageNo", p.getPageNo());
            pageItem.put("rawImagePath", p.getRawImagePath());
            pageItem.put("processedImagePath", p.getProcessedImagePath());
            pageItem.put("layout", p.getLayoutType());
            pageItem.put("rawWidth", p.getRawWidth());
            pageItem.put("rawHeight", p.getRawHeight());
            pageItem.put("processedWidth", p.getProcessedWidth());
            pageItem.put("processedHeight", p.getProcessedHeight());
            pageItem.put("avgConfidence", p.getAvgConfidence());
            pagesPayload.add(pageItem);
        }
        List<Map<String, Object>> questionRows = jdbcTemplate.queryForList("""
                SELECT qid, page_id, bbox, bbox_coord, stem, original_stem, answer_text, original_answer,
                       mark_type, score, full_score, ocr_confidence, needs_review,
                       vlm_candidate_stem, vlm_candidate_answer, review_reason, vlm_edit_ratio
                FROM question WHERE task_id = ? ORDER BY id ASC
                """, taskId);
        if (questionRows.isEmpty()) {
            return;
        }
        List<Map<String, Object>> questionsPayload = new java.util.ArrayList<>(questionRows.size());
        for (Map<String, Object> row : questionRows) {
            Map<String, Object> qItem = new HashMap<>();
            qItem.put("qid", row.get("qid"));
            Long pid = row.get("page_id") instanceof Number n ? n.longValue() : null;
            qItem.put("pageNo", pid == null ? 1 : pageIdToNo.getOrDefault(pid, 1));
            Object rawBbox = row.get("bbox");
            if (rawBbox instanceof String s && !s.isBlank()) {
                try {
                    qItem.put("bbox", objectMapper.readValue(s, List.class));
                } catch (Exception ignored) {
                    qItem.put("bbox", List.of(0, 0, 100, 100));
                }
            } else {
                qItem.put("bbox", List.of(0, 0, 100, 100));
            }
            qItem.put("bboxCoord", row.get("bbox_coord"));
            qItem.put("stem", row.get("stem"));
            qItem.put("originalStem", row.get("original_stem"));
            qItem.put("answerText", row.get("answer_text"));
            qItem.put("originalAnswer", row.get("original_answer"));
            qItem.put("markType", row.get("mark_type"));
            qItem.put("score", row.get("score"));
            qItem.put("fullScore", row.get("full_score"));
            qItem.put("ocrConfidence", row.get("ocr_confidence"));
            qItem.put("needsReview", row.get("needs_review") instanceof Number n && n.intValue() == 1);
            qItem.put("vlmCandidateStem", row.get("vlm_candidate_stem"));
            qItem.put("vlmCandidateAnswer", row.get("vlm_candidate_answer"));
            qItem.put("reviewReason", row.get("review_reason"));
            qItem.put("vlmEditRatio", row.get("vlm_edit_ratio"));
            questionsPayload.add(qItem);
        }
        payload.put("pages", pagesPayload);
        payload.put("questions", questionsPayload);
    }

    private ParseTask requireTask(Long id) {
        ParseTask task = taskMapper.selectById(id);
        if (task == null) {
            throw new BizException(404, "任务不存在");
        }
        return task;
    }

    private void applyStatus(ParseTask task, String to, String stage, int progress,
                             int retryCount, boolean clearError) {
        TaskStatusMachine.assertTransit(task.getStatus(), to);
        LambdaUpdateWrapper<ParseTask> update = new LambdaUpdateWrapper<ParseTask>()
                .eq(ParseTask::getId, task.getId())
                .eq(ParseTask::getStatus, task.getStatus())
                .eq(ParseTask::getRetryCount, task.getRetryCount() == null ? 0 : task.getRetryCount())
                .set(ParseTask::getStatus, to)
                .set(ParseTask::getStage, stage)
                .set(ParseTask::getProgress, progress)
                .set(ParseTask::getRetryCount, retryCount)
                .set(ParseTask::getUpdatedAt, LocalDateTime.now());
        if (clearError) {
            update.set(ParseTask::getErrorMsg, null).set(ParseTask::getFinishedAt, null);
        }
        if (taskMapper.update(null, update) == 0) {
            throw new BizException(409, "任务状态已变化，请刷新后重试");
        }
        task.setStatus(to);
        task.setStage(stage);
        task.setProgress(progress);
        task.setRetryCount(retryCount);
        task.setErrorMsg(null);
    }

    private void markFailed(ParseTask task, String message) {
        if (TaskStatusMachine.FAILED.equals(task.getStatus())) {
            return;
        }
        String msg = message != null && message.length() > 480 ? message.substring(0, 480) : message;
        LambdaUpdateWrapper<ParseTask> update = new LambdaUpdateWrapper<ParseTask>()
                .eq(ParseTask::getId, task.getId())
                .eq(ParseTask::getRetryCount, task.getRetryCount())
                .eq(ParseTask::getStatus, task.getStatus())
                .set(ParseTask::getStatus, TaskStatusMachine.FAILED)
                .set(ParseTask::getStage, TaskStatusMachine.FAILED)
                .set(ParseTask::getErrorMsg, msg)
                .set(ParseTask::getUpdatedAt, LocalDateTime.now())
                .set(ParseTask::getFinishedAt, LocalDateTime.now());
        taskMapper.update(null, update);
        task.setStatus(TaskStatusMachine.FAILED);
        task.setErrorMsg(msg);
    }

    private TaskResponse toResponse(ParseTask task) {
        int[] counts = counts(task.getId());
        return new TaskResponse(task.getId(), task.getTaskNo(), task.getStatus(), task.getStage(),
                task.getProgress(), task.getFileId(), task.getSubject(), task.getPageRange(),
                task.getErrorMsg(), task.getCreatedAt(), fileName(task), counts[0], counts[1]);
    }

    private String fileName(ParseTask task) {
        if (task.getFileId() == null) {
            return null;
        }
        FileRecord file = fileRecordMapper.selectById(task.getFileId());
        return file == null ? null : file.getOriginalName();
    }

    private int[] counts(Long taskId) {
        Map<String, Object> row = jdbcTemplate.queryForMap("""
                SELECT COUNT(*) AS total,
                       COALESCE(SUM(CASE WHEN mark_type IN ('wrong','half') THEN 1 ELSE 0 END), 0) AS wrong
                FROM question WHERE task_id = ?
                """, taskId);
        return new int[]{
                ((Number) row.get("total")).intValue(),
                ((Number) row.get("wrong")).intValue()
        };
    }

    private String newTaskNo() {
        return "T" + LocalDateTime.now().format(TASK_NO_FORMAT)
                + String.format("%03d", ThreadLocalRandom.current().nextInt(1000));
    }

    private String sha256Hex(String value) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            return HexFormat.of().formatHex(digest.digest(value.getBytes(StandardCharsets.UTF_8)));
        } catch (Exception ex) {
            throw new IllegalStateException("SHA-256 计算失败", ex);
        }
    }
}
