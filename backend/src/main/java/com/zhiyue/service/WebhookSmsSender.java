package com.zhiyue.service;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.zhiyue.common.BizException;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.stereotype.Component;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 通用 HTTP 网关通道：把 {phone, code} POST 给任意短信网关（云片 / Twilio / 自建中转）。
 * 只要网关返回 2xx 就算成功，响应体不解析——各家的返回格式差异太大。
 *
 * 配置：
 *   SMS_WEBHOOK_URL=https://your-gateway/send
 *   SMS_WEBHOOK_TOKEN=可选 Bearer Token
 */
@Component
@ConditionalOnProperty(name = "app.sms.provider", havingValue = "webhook")
public class WebhookSmsSender implements SmsSender {

    private static final Logger log = LoggerFactory.getLogger(WebhookSmsSender.class);

    private final String url;
    private final String token;
    private final ObjectMapper mapper = new ObjectMapper();
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .build();

    public WebhookSmsSender(@Value("${app.sms.webhook.url:}") String url,
                            @Value("${app.sms.webhook.token:}") String token) {
        this.url = url;
        this.token = token;
    }

    @Override
    public String provider() {
        return "webhook";
    }

    @Override
    public void send(String phone, String code) {
        if (url == null || url.isBlank()) {
            throw new BizException("短信网关未配置：请设置 SMS_WEBHOOK_URL");
        }
        Map<String, String> payload = new LinkedHashMap<>();
        payload.put("phone", phone);
        payload.put("code", code);
        payload.put("scene", "register");
        try {
            HttpRequest.Builder builder = HttpRequest.newBuilder(URI.create(url))
                    .timeout(Duration.ofSeconds(10))
                    .header("Content-Type", "application/json")
                    .POST(HttpRequest.BodyPublishers.ofString(mapper.writeValueAsString(payload)));
            if (token != null && !token.isBlank()) {
                builder.header("Authorization", "Bearer " + token);
            }
            HttpResponse<String> response = client.send(builder.build(), HttpResponse.BodyHandlers.ofString());
            if (response.statusCode() / 100 != 2) {
                log.warn("sms webhook rejected: status={} body={}", response.statusCode(), response.body());
                throw new BizException("短信网关返回 " + response.statusCode());
            }
            log.info("sms webhook accepted: status={}", response.statusCode());
        } catch (BizException ex) {
            throw ex;
        } catch (Exception ex) {
            log.warn("sms webhook request failed: {}", ex.toString());
            throw new BizException("短信服务暂不可用，请稍后重试");
        }
    }
}
