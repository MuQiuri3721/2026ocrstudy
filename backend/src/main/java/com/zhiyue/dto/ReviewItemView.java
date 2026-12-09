package com.zhiyue.dto;

import java.time.LocalDateTime;

public record ReviewItemView(
        Long id,
        Long questionId,
        String stem,
        String state,
        Double stability,
        Double difficulty,
        LocalDateTime dueAt,
        Integer reps,
        Integer lapses
) {
}
