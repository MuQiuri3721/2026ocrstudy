package com.zhiyue.dto;

import java.time.LocalDateTime;
import java.util.List;

public record ChatMessageView(
        Long id,
        String role,
        String content,
        String mode,
        String model,
        List<String> citations,
        Boolean grounded,
        LocalDateTime createdAt
) {
}
