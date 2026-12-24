package com.zhiyue.service;

import lombok.extern.slf4j.Slf4j;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.zhiyue.common.BizException;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.HexFormat;
import java.util.Map;

@Slf4j
@Service
public class AiClient {

    private final RestClient client;
    /** 手写笔记识别是长任务（分块 + 重试），单独用一个读超时更长的客户端。 */
    private final RestClient notesClient;
    private final String signSecret;
    private final ObjectMapper objectMapper;

    public AiClient(@Value("${app.ai.base-url}") String baseUrl,
                    @Value("${app.ai.sign-secret}") String signSecret,
                    ObjectMapper objectMapper) {
        // 使用 HTTP/1.1 简单工厂，避免 JDK HttpClient 对明文地址发起 h2c 升级导致 FastAPI 丢弃请求体
        SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(5000);
        factory.setReadTimeout(65000);
        this.client = RestClient.builder().baseUrl(baseUrl).requestFactory(factory).build();

        SimpleClientHttpRequestFactory longFactory = new SimpleClientHttpRequestFactory();
        longFactory.setConnectTimeout(5000);
        longFactory.setReadTimeout(120000);
        this.notesClient = RestClient.builder().baseUrl(baseUrl).requestFactory(longFactory).build();

        this.signSecret = signSecret == null ? "" : signSecret.trim();
        if (this.signSecret.isEmpty()) {
            throw new IllegalStateException("app.ai.sign-secret 不能为空");
        }
        this.objectMapper = objectMapper;
    }

    public void submit(Map<String, Object> payload) {
        submit(payload, "full");
    }

    public void submit(Map<String, Object> payload, String mode) {
        try {
            Map<String, Object> bodyMap = new java.util.HashMap<>(payload);
            bodyMap.put("mode", mode);
            byte[] body = objectMapper.writeValueAsBytes(bodyMap);
            String timestamp = String.valueOf(Instant.now().getEpochSecond());
            String sign = hmacHex(timestamp + "\n", body);

            client.post()
                    .uri("/internal/tasks")
                    .contentType(MediaType.APPLICATION_JSON)
                    .header("X-Timestamp", timestamp)
                    .header("X-Sign", sign)
                    .header("X-Trace-Id", java.util.Objects.toString(payload.get("traceId"), ""))
                    .body(new ByteArrayResource(body))
                    .retrieve()
                    .toBodilessEntity();
        } catch (BizException ex) {
            throw ex;
        } catch (Exception ex) {
            log.warn("AI 服务调用失败 uri={} detail={}", "/internal/tasks", ex.toString());
            throw new BizException(503, "解析服务暂时不可用，请稍后重试");
        }
    }

    @SuppressWarnings("unchecked")
    public Map<String, Object> socratic(Map<String, Object> payload, String traceId) {
        try {
            byte[] body = objectMapper.writeValueAsBytes(payload);
            String timestamp = String.valueOf(Instant.now().getEpochSecond());
            String sign = hmacHex(timestamp + "\n", body);
            return client.post()
                    .uri("/internal/socratic")
                    .contentType(MediaType.APPLICATION_JSON)
                    .header("X-Timestamp", timestamp)
                    .header("X-Sign", sign)
                    .header("X-Trace-Id", traceId == null ? "socratic" : traceId)
                    .body(new ByteArrayResource(body))
                    .retrieve()
                    .body(Map.class);
        } catch (Exception ex) {
            log.warn("AI /internal/socratic 调用失败 trace={} detail={}", traceId, ex.toString());
            return null;
        }
    }

    /** 手写笔记整页识别：分块调用视觉模型，返回 markdown 与质量统计。 */
    @SuppressWarnings("unchecked")
    public Map<String, Object> ocrNote(Map<String, Object> payload, String traceId) {
        try {
            byte[] body = objectMapper.writeValueAsBytes(payload);
            String timestamp = String.valueOf(Instant.now().getEpochSecond());
            String sign = hmacHex(timestamp + "\n", body);
            return notesClient.post()
                    .uri("/internal/notes/ocr")
                    .contentType(MediaType.APPLICATION_JSON)
                    .header("X-Timestamp", timestamp)
                    .header("X-Sign", sign)
                    .header("X-Trace-Id", traceId == null ? "notes" : traceId)
                    .body(new ByteArrayResource(body))
                    .retrieve()
                    .body(Map.class);
        } catch (Exception ex) {
            log.warn("手写笔记识别失败 trace={} detail={}", traceId, ex.toString());
            throw new BizException(503, "手写识别服务暂时不可用，请稍后重试");
        }
    }

    @SuppressWarnings("unchecked")
    public Map<String, Object> chat(Map<String, Object> payload, String traceId) {
        try {
            byte[] body = objectMapper.writeValueAsBytes(payload);
            String timestamp = String.valueOf(Instant.now().getEpochSecond());
            String sign = hmacHex(timestamp + "\n", body);
            return client.post()
                    .uri("/internal/chat")
                    .contentType(MediaType.APPLICATION_JSON)
                    .header("X-Timestamp", timestamp)
                    .header("X-Sign", sign)
                    .header("X-Trace-Id", traceId == null ? "chat" : traceId)
                    .body(new ByteArrayResource(body))
                    .retrieve()
                    .body(Map.class);
        } catch (Exception ex) {
            log.warn("AI /internal/chat 调用失败 trace={} detail={}", traceId, ex.toString());
            return null;
        }
    }

    @SuppressWarnings("unchecked")
    public Map<String, Object> profileInsight(Map<String, Object> payload, String traceId) {
        try {
            byte[] body = objectMapper.writeValueAsBytes(payload);
            String timestamp = String.valueOf(Instant.now().getEpochSecond());
            String sign = hmacHex(timestamp + "\n", body);
            return client.post()
                    .uri("/internal/profile-insight")
                    .contentType(MediaType.APPLICATION_JSON)
                    .header("X-Timestamp", timestamp)
                    .header("X-Sign", sign)
                    .header("X-Trace-Id", traceId == null ? "profile-insight" : traceId)
                    .body(new ByteArrayResource(body))
                    .retrieve()
                    .body(Map.class);
        } catch (Exception ex) {
            log.warn("AI /internal/profile-insight 调用失败 trace={} detail={}", traceId, ex.toString());
            return null;
        }
    }

    @SuppressWarnings("unchecked")
    public Map<String, Object> growthReport(Map<String, Object> payload, String traceId) {
        try {
            byte[] body = objectMapper.writeValueAsBytes(payload);
            String timestamp = String.valueOf(Instant.now().getEpochSecond());
            String sign = hmacHex(timestamp + "\n", body);
            return client.post()
                    .uri("/internal/growth-report")
                    .contentType(MediaType.APPLICATION_JSON)
                    .header("X-Timestamp", timestamp)
                    .header("X-Sign", sign)
                    .header("X-Trace-Id", traceId == null ? "growth-report" : traceId)
                    .body(new ByteArrayResource(body))
                    .retrieve()
                    .body(Map.class);
        } catch (Exception ex) {
            log.warn("AI /internal/growth-report 调用失败 trace={} detail={}", traceId, ex.toString());
            return null;
        }
    }

    @SuppressWarnings("unchecked")
    public Map<String, Object> gradeVariant(Map<String, Object> payload, String traceId) {
        try {
            byte[] body = objectMapper.writeValueAsBytes(payload);
            String timestamp = String.valueOf(Instant.now().getEpochSecond());
            String sign = hmacHex(timestamp + "\n", body);
            return client.post()
                    .uri("/internal/grade-variant")
                    .contentType(MediaType.APPLICATION_JSON)
                    .header("X-Timestamp", timestamp)
                    .header("X-Sign", sign)
                    .header("X-Trace-Id", traceId == null ? "grade-variant" : traceId)
                    .body(new ByteArrayResource(body))
                    .retrieve()
                    .body(Map.class);
        } catch (Exception ex) {
            log.warn("AI /internal/grade-variant 调用失败 trace={} detail={}", traceId, ex.toString());
            return null;
        }
    }

    @SuppressWarnings("unchecked")
    public Map<String, Object> queryTask(String taskNo, String traceId) {
        try {
            String timestamp = String.valueOf(Instant.now().getEpochSecond());
            String sign = hmacHex(timestamp + "\n", new byte[0]);
            return client.get()
                    .uri("/internal/tasks/{taskNo}", taskNo)
                    .header("X-Timestamp", timestamp)
                    .header("X-Sign", sign)
                    .header("X-Trace-Id", traceId == null ? "task-query" : traceId)
                    .retrieve()
                    .body(Map.class);
        } catch (Exception ex) {
            log.warn("AI /internal/tasks/{} 查询失败 trace={} detail={}", taskNo, traceId, ex.toString());
            return null;
        }
    }

    public boolean verify(String timestamp, byte[] body, String sign) {
        if (timestamp == null || sign == null) {
            return false;
        }
        try {
            long ts = Long.parseLong(timestamp);
            if (Math.abs(Instant.now().getEpochSecond() - ts) > 300) {
                return false;
            }
        } catch (NumberFormatException ex) {
            return false;
        }
        return constantTimeEquals(hmacHex(timestamp + "\n", body), sign);
    }

    private String hmacHex(String prefix, byte[] body) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(signSecret.getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
            mac.update(prefix.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(mac.doFinal(body));
        } catch (Exception ex) {
            throw new IllegalStateException("HMAC 计算失败", ex);
        }
    }

    private boolean constantTimeEquals(String a, String b) {
        if (a.length() != b.length()) {
            return false;
        }
        int diff = 0;
        for (int i = 0; i < a.length(); i++) {
            diff |= a.charAt(i) ^ b.charAt(i);
        }
        return diff == 0;
    }
}
