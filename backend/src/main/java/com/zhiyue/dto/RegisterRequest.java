package com.zhiyue.dto;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record RegisterRequest(
        @NotBlank @Size(min = 3, max = 20) String username,
        @NotBlank @Size(min = 8, max = 64) String password,
        @NotBlank @Email String email,
        @NotBlank String captchaId,
        @NotBlank String captchaCode,
        @NotBlank String emailCode
) {
}
