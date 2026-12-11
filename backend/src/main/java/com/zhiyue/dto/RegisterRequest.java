package com.zhiyue.dto;

import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import jakarta.validation.constraints.Size;

/**
 * 注册请求：手机号 + 短信验证码是必填的实名通道；邮箱可选。
 * 图形验证码在「发送短信验证码」那一步已经消费掉，注册不再重复校验。
 */
public record RegisterRequest(
        @NotBlank @Size(min = 3, max = 20) String username,
        @NotBlank @Size(min = 8, max = 64) String password,
        @Email String email,
        @NotNull
        @Pattern(regexp = "^1[3-9]\\d{9}$", message = "手机号格式不正确")
        String phone,
        @NotBlank String smsCode
) {
}
