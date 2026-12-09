package com.zhiyue.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.zhiyue.common.BizException;
import com.zhiyue.common.UserContext;
import com.zhiyue.dto.TaskResponse;
import com.zhiyue.entity.FileRecord;
import com.zhiyue.entity.ParseTask;
import com.zhiyue.mapper.ParseTaskMapper;
import org.slf4j.MDC;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.HashMap;
import java.util.HexFormat;
import java.util.Map;
import java.util.concurrent.ThreadLocalRandom;

@Service
public class TaskService {

    private static final DateTimeFormatter TASK_NO_FORMAT = DateTimeFormatter.ofPattern("yyyyMMddHHmmss");
    private static final String PIPELINE_VERSION = "v1";
    private static final String DEFAULT_PAGE_RANGE = "1-10";

    private final ParseTaskMapper taskMapper;
    private final StorageService storageService;
    private final AiClient aiClient;

    public TaskService(ParseTaskMapper taskMapper, StorageService storageService, AiClient aiClient) {
        this.taskMapper = taskMapper;
        this.storageService = storageService;
        this.aiClient = aiClient;
    }

    public TaskResponse create(Long userId, Long fileId, String subject, String pageRange) {
        FileRecord file = storageService.requireOwned(fileId);
        String range = (pageRange == null || pageRange.isBlank()) ? DEFAULT_PAGE_RANGE : pageRange;
        String idempotentKey = sha256Hex(String.join(":",
                file.getSha256(), String.valueOf(userId), subject, range, PIPELINE_VERSION));

        ParseTask existing = taskMapper.selectOne(new LambdaQueryWrapper<ParseTask>()
                .eq(ParseTask::getIdempotentKey, idempotentKey)
                .ne(ParseTask::getStatus, "FAILED")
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
        task.setStatus("CREATED");
        task.setStage("CREATED");
        task.setProgress(0);
        task.setRetryCount(0);
        task.setIdempotentKey(idempotentKey);
        task.setPipelineVersion(PIPELINE_VERSION);
        taskMapper.insert(task);

        Map<String, Object> payload = new HashMap<>();
        payload.put("taskNo", task.getTaskNo());
        payload.put("traceId", task.getTraceId());
        payload.put("userId", userId);
        payload.put("fileId", fileId);
        payload.put("filePath", "uploads/" + file.getStoragePath());
        payload.put("subject", subject);
        payload.put("pageRange", range);

        try {
            aiClient.submit(payload);
        } catch (BizException ex) {
            markFailed(task.getId(), ex.getMessage());
            throw ex;
        }

        ParseTask update = new ParseTask();
        update.setId(task.getId());
        update.setStatus("QUEUED");
        update.setStage("QUEUED");
        update.setProgress(0);
        taskMapper.updateById(update);
        task.setStatus("QUEUED");
        task.setStage("QUEUED");
        return toResponse(task);
    }

    public Page<TaskResponse> list(int page, int size, String status) {
        Page<ParseTask> query = new Page<>(page, size);
        LambdaQueryWrapper<ParseTask> wrapper = new LambdaQueryWrapper<ParseTask>()
                .orderByDesc(ParseTask::getId);
        if (status != null && !status.isBlank()) {
            wrapper.eq(ParseTask::getStatus, status);
        }
        Page<ParseTask> result = taskMapper.selectPage(query, wrapper);
        Page<TaskResponse> response = new Page<>(result.getCurrent(), result.getSize(), result.getTotal());
        response.setRecords(result.getRecords().stream().map(this::toResponse).toList());
        return response;
    }

    public TaskResponse detail(Long id) {
        ParseTask task = taskMapper.selectById(id);
        if (task == null) {
            throw new BizException(404, "任务不存在");
        }
        return toResponse(task);
    }

    public void delete(Long id) {
        ParseTask task = taskMapper.selectById(id);
        if (task == null) {
            throw new BizException(404, "任务不存在");
        }
        taskMapper.deleteById(id);
    }

    private void markFailed(Long id, String message) {
        ParseTask update = new ParseTask();
        update.setId(id);
        update.setStatus("FAILED");
        update.setStage("FAILED");
        update.setErrorMsg(message != null && message.length() > 480 ? message.substring(0, 480) : message);
        update.setFinishedAt(LocalDateTime.now());
        taskMapper.updateById(update);
    }

    private TaskResponse toResponse(ParseTask task) {
        return new TaskResponse(task.getId(), task.getTaskNo(), task.getStatus(), task.getStage(),
                task.getProgress(), task.getFileId(), task.getSubject(), task.getPageRange(),
                task.getErrorMsg(), task.getCreatedAt());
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
