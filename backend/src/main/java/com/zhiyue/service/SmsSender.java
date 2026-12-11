package com.zhiyue.service;

/**
 * 短信通道抽象：接哪家由 app.sms.provider 决定（log / aliyun / webhook）。
 */
public interface SmsSender {

    String provider();

    /** 发送登录/注册验证码。失败应抛 BusinessException，由上层转成 400。 */
    void send(String phone, String code);
}
