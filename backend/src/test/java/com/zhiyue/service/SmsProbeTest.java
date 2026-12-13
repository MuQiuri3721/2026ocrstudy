package com.zhiyue.service;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import static org.junit.jupiter.api.Assertions.assertEquals;

/**
 * 短信通道连通性探针：只在设置了 SMS_PROBE_PHONE 时才跑。
 *
 * <pre>
 * Windows PowerShell:
 *   $env:SMS_PROBE_PHONE="13800000000"
 *   $env:ALIYUN_SMS_API="dypns"
 *   $env:ALIYUN_SMS_ACCESS_KEY_ID="..."
 *   $env:ALIYUN_SMS_ACCESS_KEY_SECRET="..."
 *   $env:ALIYUN_SMS_SIGN_NAME="..."
 *   $env:ALIYUN_SMS_TEMPLATE_CODE="..."
 *   mvn -q -Dtest=SmsProbeTest test
 * </pre>
 *
 * 失败时会把服务商原始返回打出来（Code / Message / RequestId），按提示改配置即可。
 */
class SmsProbeTest {

    private static final Logger log = LoggerFactory.getLogger(SmsProbeTest.class);

    @Test
    @EnabledIfEnvironmentVariable(named = "SMS_PROBE_PHONE", matches = ".+")
    void sendOneRealSms() throws Exception {
        String api = System.getenv().getOrDefault("ALIYUN_SMS_API", "dysms");
        String endpoint = System.getenv().getOrDefault(
                "ALIYUN_SMS_ENDPOINT",
                "dypns".equalsIgnoreCase(api)
                        ? "https://dypnsapi.aliyuncs.com/"
                        : "https://dysmsapi.aliyuncs.com/");
        AliyunSmsSender sender = new AliyunSmsSender(
                System.getenv().getOrDefault("ALIYUN_SMS_ACCESS_KEY_ID", ""),
                System.getenv().getOrDefault("ALIYUN_SMS_ACCESS_KEY_SECRET", ""),
                System.getenv().getOrDefault("ALIYUN_SMS_SIGN_NAME", ""),
                System.getenv().getOrDefault("ALIYUN_SMS_TEMPLATE_CODE", ""),
                System.getenv().getOrDefault("ALIYUN_SMS_REGION_ID", "cn-hangzhou"),
                endpoint,
                api,
                5,
                60);

        String phone = System.getenv("SMS_PROBE_PHONE");
        JsonNode body = sender.call(phone, "123456");
        log.info("provider response: {}", body.toPrettyString());
        System.out.println("=== SMS PROBE RESPONSE ===");
        System.out.println(body.toPrettyString());
        assertEquals("OK", body.path("Code").asText(""), "短信未发送成功，请看上面的 Code/Message");
    }
}
