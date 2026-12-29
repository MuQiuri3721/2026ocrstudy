package com.zhiyue.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;

public record CreateTaskRequest(
        @NotNull(message = "文件编号不能为空") Long fileId,
        @NotBlank(message = "所属学科不能为空") String subject,
        @Pattern(regexp = "[\\d\\s,\\-—–－，]*", message = "页码格式应如 1、1-4 或 1,3")
        String pageRange,
        @Pattern(regexp = "fast|precise", message = "parseMode 只能是 fast 或 precise")
        String parseMode
) {
}
