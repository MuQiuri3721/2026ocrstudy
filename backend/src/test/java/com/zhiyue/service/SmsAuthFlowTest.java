package com.zhiyue.service;

import com.zhiyue.common.BizException;
import com.zhiyue.dto.CaptchaResponse;
import com.zhiyue.dto.RegisterRequest;
import com.zhiyue.entity.SysUser;
import com.zhiyue.mapper.SysUserMapper;
import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.ActiveProfiles;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * 短信注册链路：图形码 → 短信码（60s 冷却）→ 注册。
 */
@SpringBootTest
@ActiveProfiles("test")
class SmsAuthFlowTest {

    private static final String PHONE = "13900139000";

    @Autowired
    private AuthService authService;

    @Autowired
    private VerificationCodeStore codeStore;

    @Autowired
    private SysUserMapper userMapper;

    @BeforeEach
    void cleanUp() {
        userMapper.delete(new LambdaQueryWrapper<SysUser>()
                .eq(SysUser::getPhone, PHONE)
                .or()
                .eq(SysUser::getUsername, "sms_user"));
        codeStore.delete("sms:cooldown:" + PHONE);
        codeStore.delete("sms:daily:" + PHONE);
        codeStore.delete("sms:code:" + PHONE);
    }

    private String[] captcha() {
        CaptchaResponse response = authService.newCaptcha();
        String answer = codeStore.get("captcha:" + response.captchaId());
        return new String[]{response.captchaId(), answer};
    }

    @Test
    void captchaReturnsImageAndAnswerIsStored() {
        CaptchaResponse response = authService.newCaptcha();
        assertNotNull(response.captchaId());
        assertTrue(response.image().startsWith("data:image/png;base64,"), response.image().substring(0, 24));
        assertNotNull(codeStore.get("captcha:" + response.captchaId()));
    }

    @Test
    void smsCodeRequiresCaptchaAndRespectsCooldown() {
        String[] cap = captcha();
        authService.sendSmsCode(PHONE, cap[0], cap[1]);
        assertNotNull(codeStore.get("sms:code:" + PHONE));

        String[] second = captcha();
        BizException tooFast = assertThrows(BizException.class,
                () -> authService.sendSmsCode(PHONE, second[0], second[1]));
        assertEquals(429, tooFast.getCode());
    }

    @Test
    void wrongCaptchaIsRejected() {
        String[] cap = captcha();
        BizException error = assertThrows(BizException.class,
                () -> authService.sendSmsCode(PHONE, cap[0], "wrong"));
        assertTrue(error.getMessage().contains("图形验证码"));
    }

    @Test
    void registerWithWrongSmsCodeFailsAndRightCodeSucceeds() {
        String[] cap = captcha();
        authService.sendSmsCode(PHONE, cap[0], cap[1]);
        String smsCode = codeStore.get("sms:code:" + PHONE);

        BizException wrong = assertThrows(BizException.class,
                () -> authService.register(new RegisterRequest("sms_user", "password123",
                        null, PHONE, "000000".equals(smsCode) ? "111111" : "000000")));
        assertTrue(wrong.getMessage().contains("短信验证码"));

        var response = authService.register(new RegisterRequest("sms_user", "password123",
                "sms@example.com", PHONE, smsCode));
        assertNotNull(response.token());

        SysUser saved = userMapper.selectOne(new LambdaQueryWrapper<SysUser>().eq(SysUser::getPhone, PHONE));
        assertNotNull(saved);
        assertEquals("sms@example.com", saved.getEmail());
    }

    @Test
    void registeredPhoneCannotRequestAnotherCode() {
        String[] cap = captcha();
        authService.sendSmsCode(PHONE, cap[0], cap[1]);
        String smsCode = codeStore.get("sms:code:" + PHONE);
        authService.register(new RegisterRequest("sms_user", "password123", null, PHONE, smsCode));

        String[] again = captcha();
        BizException error = assertThrows(BizException.class,
                () -> authService.sendSmsCode(PHONE, again[0], again[1]));
        assertTrue(error.getMessage().contains("已注册"));
    }
}
