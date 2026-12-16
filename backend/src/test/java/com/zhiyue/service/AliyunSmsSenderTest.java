package com.zhiyue.service;

import com.sun.net.httpserver.HttpServer;
import com.zhiyue.common.BizException;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.lang.reflect.Field;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class AliyunSmsSenderTest {

    private HttpServer server;
    private final AtomicReference<String> responseBody = new AtomicReference<>("{\"Code\":\"OK\",\"BizId\":\"B1\"}");
    private final AtomicReference<String> lastQuery = new AtomicReference<>("");

    @BeforeEach
    void startServer() throws Exception {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/", exchange -> {
            lastQuery.set(exchange.getRequestURI().getRawQuery());
            byte[] body = responseBody.get().getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().add("Content-Type", "application/json");
            exchange.sendResponseHeaders(200, body.length);
            exchange.getResponseBody().write(body);
            exchange.close();
        });
        server.start();
    }

    @AfterEach
    void stopServer() {
        if (server != null) {
            server.stop(0);
        }
    }

    private String endpoint() {
        return "http://127.0.0.1:" + server.getAddress().getPort() + "/";
    }

    private AliyunSmsSender sender(String ak, String sk, String sign, String template, String api, String endpoint) {
        return new AliyunSmsSender(ak, sk, sign, template, "cn-hangzhou", endpoint, api, 5, 60);
    }

    private AliyunSmsSender dypnsSender() {
        return sender("ak", "sk", "\\u6052\\u521b\\u8054\\u4f17", "100001", "dypns", endpoint());
    }

    private static String field(Object target, String name) throws Exception {
        Field f = target.getClass().getDeclaredField(name);
        f.setAccessible(true);
        return String.valueOf(f.get(target));
    }

    @Test
    void blankConfigIsRejected() {
        AliyunSmsSender blank = sender("", "sk", "恒创联众", "100001", "dypns", endpoint());
        BizException ex = assertThrows(BizException.class, () -> blank.send("13800138000", "123456"));
        assertTrue(ex.getMessage().contains("未配置"));
    }

    @Test
    void dypnsSendSuccessDecodesSignNameAndBuildsParams() throws Exception {
        AliyunSmsSender sender = dypnsSender();
        String expectedSign = new String(new char[]{0x6052, 0x521b, 0x8054, 0x4f17});
        assertEquals(expectedSign, field(sender, "signName"));
        assertEquals("aliyun:dypns", sender.provider());

        sender.send("13800138000", "654321");

        String query = lastQuery.get();
        assertTrue(query.contains("Action=SendSmsVerifyCode"));
        assertTrue(query.contains("PhoneNumber=13800138000"));
        assertTrue(query.contains("CodeLength=6"));
        assertTrue(query.contains("ValidTime=300"));
        assertTrue(query.contains("Interval=60"));
        assertTrue(query.contains("SignName=%E6%81%92%E5%88%9B%E8%81%94%E4%BC%97"));
    }

    @Test
    void rejectedProviderCodesBecomeReadableMessages() {
        AliyunSmsSender sender = dypnsSender();
        String[][] cases = {
                {"isv.BUSINESS_LIMIT_CONTROL", "发送过于频繁"},
                {"isv.AMOUNT_NOT_ENOUGH", "短信余量不足"},
                {"isv.SMS_SIGNATURE_ILLEGAL", "签名不可用"},
                {"isv.SIGN_NAME_ILLEGAL", "签名不可用"},
                {"isv.SMS_TEMPLATE_ILLEGAL", "模板不可用"},
                {"InvalidAccessKeyId.NotFound", "AccessKey 无效"},
                {"SignatureDoesNotMatch", "签名校验失败"},
                {"OTHER_CODE", "服务商返回 OTHER_CODE"}
        };
        for (String[] item : cases) {
            String providerMsg = "OTHER_CODE".equals(item[0]) ? "" : "raw";
            responseBody.set("{\"Code\":\"" + item[0] + "\",\"Message\":\"" + providerMsg + "\",\"RequestId\":\"r1\"}");
            BizException ex = assertThrows(BizException.class, () -> sender.send("13800138000", "123456"));
            assertTrue(ex.getMessage().contains(item[1]), "code=" + item[0] + " msg=" + ex.getMessage());
        }
        responseBody.set("{\"Code\":\"RAW_ERR\",\"Message\":\"原始错误信息\"}");
        BizException raw = assertThrows(BizException.class, () -> sender.send("13800138000", "123456"));
        assertTrue(raw.getMessage().contains("原始错误信息"));
    }

    @Test
    void dysmsVariantUsesSendSmsAction() {
        AliyunSmsSender sender = sender("ak", "sk", "恒创联众", "SMS_1", "dysms", endpoint());
        sender.send("13800138000", "123456");
        String query = lastQuery.get();
        assertTrue(query.contains("Action=SendSms"));
        assertTrue(query.contains("PhoneNumbers=13800138000"));
    }

    @Test
    void dypnsSwitchesDysmsEndpointAutomatically() throws Exception {
        AliyunSmsSender sender = sender("ak", "sk", "恒创联众", "100001", "dypns", "https://dysmsapi.aliyuncs.com/");
        assertEquals("https://dypnsapi.aliyuncs.com/", field(sender, "endpoint"));
    }

    @Test
    void transportFailureIsWrappedIntoBizException() {
        AliyunSmsSender sender = sender("ak", "sk", "恒创联众", "100001", "dypns", "http://[::1");
        BizException ex = assertThrows(BizException.class, () -> sender.send("13800138000", "123456"));
        assertTrue(ex.getMessage().contains("暂不可用"));
    }
}
