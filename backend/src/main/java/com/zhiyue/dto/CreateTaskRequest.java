package com.zhiyue.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;

public record CreateTaskRequest(
        @NotNull Long fileId,
        @NotBlank String subject,
        @Pattern(regexp = "\\d{1,2}-\\d{1,2}", message = "格式应为 1-10")
        String pageRange,
        @Pattern(regexp = "fast|precise", message = "parseMode 只能是 fast 或 precise")
        String parseMode
) {
}
