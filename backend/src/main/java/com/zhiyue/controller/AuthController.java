package com.zhiyue.controller;

import com.zhiyue.common.ApiResponse;
import com.zhiyue.common.BizException;
import com.zhiyue.common.UserContext;
import com.zhiyue.dto.AuthResponse;
import com.zhiyue.dto.CaptchaResponse;
import com.zhiyue.dto.LoginRequest;
import com.zhiyue.dto.RegisterRequest;
import com.zhiyue.dto.SendCodeRequest;
import com.zhiyue.dto.SmsCodeRequest;
import com.zhiyue.dto.UserProfile;
import com.zhiyue.service.AuthService;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/auth")
public class AuthController {

    private final AuthService authService;

    public AuthController(AuthService authService) {
        this.authService = authService;
    }

    /** 图形验证码（算术式图片，base64） */
    @PostMapping("/captcha")
    public ApiResponse<CaptchaResponse> captcha() {
        return ApiResponse.ok(authService.newCaptcha());
    }

    /** 邮箱验证码（可选通道，保留兼容） */
    @PostMapping("/code/email")
    public ApiResponse<Void> sendEmailCode(@Valid @RequestBody SendCodeRequest request) {
        authService.sendEmailCode(request.email());
        return ApiResponse.ok(null);
    }

    /** 短信验证码：必须带图形码，60 秒冷却 + 每日上限 */
    @PostMapping("/code/sms")
    public ApiResponse<Void> sendSmsCode(@Valid @RequestBody SmsCodeRequest request) {
        authService.sendSmsCode(request.phone(), request.captchaId(), request.captchaCode());
        return ApiResponse.ok(null);
    }

    @PostMapping("/register")
    public ApiResponse<AuthResponse> register(@Valid @RequestBody RegisterRequest request) {
        return ApiResponse.ok(authService.register(request));
    }

    @PostMapping("/login")
    public ApiResponse<AuthResponse> login(@Valid @RequestBody LoginRequest request) {
        return ApiResponse.ok(authService.login(request));
    }

    @GetMapping("/me")
    public ApiResponse<UserProfile> me() {
        Long userId = UserContext.getUserId();
        if (userId == null) {
            throw new BizException(401, "未登录");
        }
        return ApiResponse.ok(authService.profile(userId));
    }
}
