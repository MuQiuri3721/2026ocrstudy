package com.zhiyue.dto;

import java.time.LocalDateTime;
import java.util.List;

public record TaskDetailResponse(
        Long id,
        String taskNo,
        String status,
        String stage,
        Integer progress,
        Long fileId,
        String subject,
        String pageRange,
        String errorMsg,
        Integer retryCount,
        LocalDateTime createdAt,
        LocalDateTime updatedAt,
        LocalDateTime finishedAt,
        List<PageView> pages,
        String fileName,
        Integer questionCount,
        Integer wrongCount
) {
}
