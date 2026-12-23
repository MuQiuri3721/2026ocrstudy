package com.zhiyue.dto;

import java.time.LocalDateTime;
import java.util.List;

public record ReviewItemView(
        Long id,
        Long questionId,
        Long taskId,
        String qid,
        String stem,
        String studentAnswer,
        String state,
        Double stability,
        Double difficulty,
        LocalDateTime dueAt,
        Integer reps,
        Integer lapses,
        String errorType,
        String explanation,
        List<String> citations,
        String subject,
        String taskTitle,
        String kpCode,
        String kpName
) {
}
