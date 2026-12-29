package com.zhiyue.dto;

import jakarta.validation.constraints.NotNull;

public record EnqueueReviewRequest(@NotNull(message = "题目编号不能为空") Long questionId) {
}
