package com.zhiyue.dto;

import jakarta.validation.constraints.NotNull;

public record EnqueueReviewRequest(@NotNull Long questionId) {
}
