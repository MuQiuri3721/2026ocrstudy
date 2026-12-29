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
        @NotBlank(message = "用户名不能为空") @Size(min = 3, max = 20, message = "用户名长度需为 3–20 位") String username,
        @NotBlank(message = "密码不能为空") @Size(min = 8, max = 64, message = "密码长度需为 8–64 位") String password,
        @Email(message = "邮箱格式不正确") String email,
        @NotNull(message = "手机号不能为空")
        @Pattern(regexp = "^1[3-9]\\d{9}$", message = "手机号格式不正确")
        String phone,
        @NotBlank(message = "短信验证码不能为空") String smsCode
) {
}
