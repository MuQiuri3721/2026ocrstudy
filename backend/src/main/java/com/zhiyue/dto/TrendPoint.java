package com.zhiyue.dto;

import java.math.BigDecimal;
import java.time.LocalDateTime;

public record TrendPoint(
        String kpCode,
        String kpName,
        BigDecimal examScore,
        BigDecimal masteryAfter,
        LocalDateTime createdAt
) {
}
