package com.zhiyue.dto;

import jakarta.validation.constraints.DecimalMax;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.Pattern;

import java.math.BigDecimal;

public record UpdateQuestionRequest(
        String stem,
        String answerText,
        @Pattern(regexp = "correct|half|wrong|none", message = "markType 只能是 correct/half/wrong/none")
        String markType,
        @DecimalMin(value = "0.0", message = "score 不能小于 0")
        @DecimalMax(value = "999.9", message = "score 不能超过 999.9")
        BigDecimal score
) {
}
