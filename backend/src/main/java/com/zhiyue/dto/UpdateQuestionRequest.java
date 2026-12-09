package com.zhiyue.dto;

import java.math.BigDecimal;

public record UpdateQuestionRequest(
        String stem,
        String answerText,
        String markType,
        BigDecimal score
) {
}
