package com.zhiyue.service;

public interface VerificationSender {

    void send(String email, String code);
}
