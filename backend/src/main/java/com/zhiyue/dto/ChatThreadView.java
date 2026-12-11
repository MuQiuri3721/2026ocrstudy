package com.zhiyue.dto;

import java.time.LocalDateTime;

public record ChatThreadView(
        Long id,
        String title,
        String mode,
        Integer messageCount,
        LocalDateTime updatedAt
) {
}
