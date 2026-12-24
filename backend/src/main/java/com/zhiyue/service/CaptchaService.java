package com.zhiyue.service;

import com.wf.captcha.SpecCaptcha;
import com.zhiyue.common.BizException;
import com.zhiyue.dto.CaptchaResponse;
import org.springframework.stereotype.Service;

import java.time.Duration;
import java.util.UUID;

/**
 * 图形验证码：easy-captcha 的字符型图片码（130x48，4 位，带干扰线与噪点）。
 * 答案存入 {@link VerificationCodeStore}，5 分钟有效、用后即焚。
 *
 * 注：不用 ArithmeticCaptcha —— 它依赖 Nashorn 脚本引擎，JDK 15+ 已移除。
 */
@Service
public class CaptchaService {

    private static final Duration TTL = Duration.ofMinutes(5);
    private static final String PREFIX = "captcha:";

    private final VerificationCodeStore codeStore;

    public CaptchaService(VerificationCodeStore codeStore) {
        this.codeStore = codeStore;
    }

    public CaptchaResponse newCaptcha() {
        SpecCaptcha captcha = new SpecCaptcha(130, 48, 4);
        String id = UUID.randomUUID().toString().replace("-", "");
        codeStore.put(PREFIX + id, captcha.text(), TTL);
        return new CaptchaResponse(id, captcha.toBase64());
    }

    /** 校验并消费图形码；无论成功失败均立即作废，防止同一图形码被暴力枚举。 */
    public void verify(String captchaId, String input) {
        String key = PREFIX + captchaId;
        String expected = codeStore.get(key);
        codeStore.delete(key);
        if (expected == null) {
            throw new BizException("图形验证码已过期，请点击刷新");
        }
        if (input == null || !expected.equalsIgnoreCase(input.trim())) {
            throw new BizException("图形验证码错误");
        }
    }
}
