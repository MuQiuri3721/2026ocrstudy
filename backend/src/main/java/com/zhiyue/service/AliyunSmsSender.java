package com.zhiyue.service;

import com.fasterxml.jackson.databind.JsonNode;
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
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.TreeMap;
import java.util.UUID;

/**
 * 阿里云短信（SendSms，RPC 风格 + HMAC-SHA1 签名）。
 * 官方文档：https://help.aliyun.com/zh/sms/developer-reference/api-dysmsapi-2017-05-25-sendsms
 *
 * 需要的配置（全部走环境变量，不写进仓库）：
 *   ALIYUN_SMS_ACCESS_KEY_ID / ALIYUN_SMS_ACCESS_KEY_SECRET
 *   ALIYUN_SMS_SIGN_NAME（已审核的签名） / ALIYUN_SMS_TEMPLATE_CODE（已审核的模板）
 */
@Component
@ConditionalOnProperty(name = "app.sms.provider", havingValue = "aliyun")
public class AliyunSmsSender implements SmsSender {

    private static final Logger log = LoggerFactory.getLogger(AliyunSmsSender.class);
    private static final String ACTION = "SendSms";
    private static final String VERSION = "2017-05-25";
    private static final DateTimeFormatter TS =
            DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss'Z'");

    private final String accessKeyId;
    private final String accessKeySecret;
    private final String signName;
    private final String templateCode;
    private final String regionId;
    private final String endpoint;
    private final ObjectMapper mapper = new ObjectMapper();
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(5))
            .build();

    public AliyunSmsSender(@Value("${app.sms.aliyun.access-key-id:}") String accessKeyId,
                           @Value("${app.sms.aliyun.access-key-secret:}") String accessKeySecret,
                           @Value("${app.sms.aliyun.sign-name:}") String signName,
                           @Value("${app.sms.aliyun.template-code:}") String templateCode,
                           @Value("${app.sms.aliyun.region-id:cn-hangzhou}") String regionId,
                           @Value("${app.sms.aliyun.endpoint:https://dysmsapi.aliyuncs.com/}") String endpoint) {
        this.accessKeyId = accessKeyId;
        this.accessKeySecret = accessKeySecret;
        this.signName = signName;
        this.templateCode = templateCode;
        this.regionId = regionId;
        this.endpoint = endpoint;
    }

    @Override
    public String provider() {
        return "aliyun";
    }

    @Override
    public void send(String phone, String code) {
        if (accessKeyId == null || accessKeyId.isBlank()
                || accessKeySecret == null || accessKeySecret.isBlank()
                || signName == null || signName.isBlank()
                || templateCode == null || templateCode.isBlank()) {
            throw new BizException("短信通道未配置：请设置 ALIYUN_SMS_ACCESS_KEY_ID / ACCESS_KEY_SECRET / SIGN_NAME / TEMPLATE_CODE");
        }

        Map<String, String> params = new TreeMap<>();
        params.put("AccessKeyId", accessKeyId);
        params.put("Action", ACTION);
        params.put("Format", "JSON");
        params.put("PhoneNumbers", phone);
        params.put("RegionId", regionId);
        params.put("SignName", signName);
        params.put("SignatureMethod", "HMAC-SHA1");
        params.put("SignatureNonce", UUID.randomUUID().toString());
        params.put("SignatureVersion", "1.0");
        params.put("TemplateCode", templateCode);
        params.put("TemplateParam", mapper.valueToTree(Map.of("code", code)).toString());
        params.put("Timestamp", ZonedDateTime.now(ZoneOffset.UTC).format(TS));
        params.put("Version", VERSION);

        String signature = AliyunRpcSigner.sign(params, accessKeySecret, "GET");
        Map<String, String> signed = new LinkedHashMap<>(params);
        signed.put("Signature", signature);

        URI uri = URI.create(endpoint + "?" + AliyunRpcSigner.canonicalQuery(signed));
        HttpRequest request = HttpRequest.newBuilder(uri)
                .timeout(Duration.ofSeconds(10))
                .GET()
                .build();
        try {
            HttpResponse<String> response = client.send(request, HttpResponse.BodyHandlers.ofString());
            JsonNode body = mapper.readTree(response.body());
            String resultCode = body.path("Code").asText("");
            if (!"OK".equalsIgnoreCase(resultCode)) {
                log.warn("aliyun sms rejected: phone={} code={} message={}",
                        mask(phone), resultCode, body.path("Message").asText(""));
                throw new BizException("短信发送失败：" + body.path("Message").asText("服务商返回 " + resultCode));
            }
            log.info("aliyun sms accepted: phone={} bizId={}", mask(phone), body.path("BizId").asText(""));
        } catch (BizException ex) {
            throw ex;
        } catch (Exception ex) {
            log.warn("aliyun sms request failed: phone={} err={}", mask(phone), ex.toString());
            throw new BizException("短信服务暂不可用，请稍后重试");
        }
    }

    private static String mask(String phone) {
        if (phone == null || phone.length() < 7) {
            return "***";
        }
        return phone.substring(0, 3) + "****" + phone.substring(phone.length() - 4);
    }
}
