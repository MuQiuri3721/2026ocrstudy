package com.zhiyue.service;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

@Component
@ConditionalOnProperty(name = "app.mail.enabled", havingValue = "false", matchIfMissing = true)
public class LogVerificationSender implements VerificationSender {

    private static final Logger log = LoggerFactory.getLogger(LogVerificationSender.class);

    @Override
    public void send(String email, String code) {
        log.info("dev mode: verification code for {} is {}", email, code);
    }
}
