package com.zhiyue.dto;

import java.time.LocalDateTime;

public record TaskResponse(
        Long id,
        String taskNo,
        String status,
        String stage,
        Integer progress,
        Long fileId,
        String subject,
        String pageRange,
        String errorMsg,
        LocalDateTime createdAt,
        String fileName,
        Integer questionCount,
        Integer wrongCount
) {
}
