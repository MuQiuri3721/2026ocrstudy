package com.zhiyue.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;

/**
 * 发送短信验证码前的校验参数：手机号 + 图形验证码。
 * 强制先过图形码，避免短信接口被刷。
 */
public record SmsCodeRequest(
        @NotBlank
        @Pattern(regexp = "^1[3-9]\\d{9}$", message = "手机号格式不正确")
        String phone,
        @NotBlank String captchaId,
        @NotBlank String captchaCode
) {
}
