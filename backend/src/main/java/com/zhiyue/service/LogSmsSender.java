package com.zhiyue.service;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

/**
 * 本地/演示通道：不真发短信，把验证码写进日志，方便本地联调与自动化测试。
 */
@Component
@ConditionalOnProperty(name = "app.sms.provider", havingValue = "log", matchIfMissing = true)
public class LogSmsSender implements SmsSender {

    private static final Logger log = LoggerFactory.getLogger(LogSmsSender.class);

    @Override
    public String provider() {
        return "log";
    }

    @Override
    public void send(String phone, String code) {
        log.info("dev mode: sms code for {} is {}", phone, code);
    }
}
