package com.zhiyue.dto;

/**
 * 图形验证码。image 为 data URI（data:image/png;base64,...），前端可直接放进 img。
 */
public record CaptchaResponse(String captchaId, String image) {
}
