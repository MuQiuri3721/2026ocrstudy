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
 * 阿里云短信（RPC 风格 + HMAC-SHA1 签名），支持两种产品：
 *
 * <p>1) {@code api=dysms}（短信服务，需已审核的签名与模板，企业/个人资质要求高）
 *    endpoint https://dysmsapi.aliyuncs.com/  Action SendSms
 *
 * <p>2) {@code api=dypns}（短信认证服务，个人可开通、无需资质审核、按次计费）
 *    endpoint https://dypnsapi.aliyuncs.com/  Action SendSmsVerifyCode
 *
 * <p>配置全部走环境变量，不写进仓库：
 * ALIYUN_SMS_ACCESS_KEY_ID / ALIYUN_SMS_ACCESS_KEY_SECRET / ALIYUN_SMS_SIGN_NAME / ALIYUN_SMS_TEMPLATE_CODE
 */
@Component
@ConditionalOnProperty(name = "app.sms.provider", havingValue = "aliyun")
public class AliyunSmsSender implements SmsSender {

    private static final Logger log = LoggerFactory.getLogger(AliyunSmsSender.class);
    private static final DateTimeFormatter TS = DateTimeFormatter.ofPattern("yyyy-MM-dd'T'HH:mm:ss'Z'");

    private final String accessKeyId;
    private final String accessKeySecret;
    private final String signName;
    private final String templateCode;
    private final String regionId;
    private final String endpoint;
    private final String api;
    private final int codeTtlSeconds;
    private final int intervalSeconds;
    private final ObjectMapper mapper = new ObjectMapper();
    private final HttpClient client = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build();

    public AliyunSmsSender(@Value("${app.sms.aliyun.access-key-id:}") String accessKeyId,
                           @Value("${app.sms.aliyun.access-key-secret:}") String accessKeySecret,
                           @Value("${app.sms.aliyun.sign-name:}") String signName,
                           @Value("${app.sms.aliyun.template-code:}") String templateCode,
                           @Value("${app.sms.aliyun.region-id:cn-hangzhou}") String regionId,
                           @Value("${app.sms.aliyun.endpoint:https://dysmsapi.aliyuncs.com/}") String endpoint,
                           @Value("${app.sms.aliyun.api:dysms}") String api,
                           @Value("${app.sms.code-ttl-minutes:5}") int codeTtlMinutes,
                           @Value("${app.sms.cooldown-seconds:60}") int intervalSeconds) {
        this.accessKeyId = accessKeyId;
        this.accessKeySecret = accessKeySecret;
        // .env 以 properties 方式加载时会自动解码 Unicode 转义；容器 env_file 原样传入时在此兜底解码
        this.signName = decodeUnicodeEscapes(signName);
        this.templateCode = templateCode;
        this.regionId = regionId;
        this.api = (api == null || api.isBlank()) ? "dysms" : api.trim().toLowerCase();
        this.endpoint = ("dypns".equals(this.api) && endpoint.contains("dysmsapi"))
                ? "https://dypnsapi.aliyuncs.com/"
                : endpoint;
        this.codeTtlSeconds = Math.max(60, codeTtlMinutes * 60);
        this.intervalSeconds = Math.max(60, intervalSeconds);
    }

    @Override
    public String provider() {
        return "aliyun:" + api;
    }

    @Override
    public void send(String phone, String code) {
        if (isBlank(accessKeyId) || isBlank(accessKeySecret) || isBlank(signName) || isBlank(templateCode)) {
            throw new BizException("短信通道未配置：请设置 ALIYUN_SMS_ACCESS_KEY_ID / ACCESS_KEY_SECRET / SIGN_NAME / TEMPLATE_CODE");
        }
        try {
            JsonNode body = call(phone, code);
            String code1 = body.path("Code").asText("");
            if (!"OK".equalsIgnoreCase(code1)) {
                log.warn("aliyun sms rejected: api={} phone={} code={} message={} requestId={}",
                        api, mask(phone), code1, body.path("Message").asText(""), body.path("RequestId").asText(""));
                throw new BizException("短信发送失败：" + describe(code1, body.path("Message").asText("")));
            }
            String bizId = body.path("BizId").asText(body.path("Model").path("BizId").asText(""));
            log.info("aliyun sms accepted: api={} phone={} bizId={}", api, mask(phone), bizId);
        } catch (BizException ex) {
            throw ex;
        } catch (Exception ex) {
            log.warn("aliyun sms request failed: api={} phone={} err={}", api, mask(phone), ex.toString());
            throw new BizException("短信服务暂不可用，请稍后重试");
        }
    }

    /** 发一条短信并返回服务商原始响应，供排查配置用。 */
    public JsonNode call(String phone, String code) throws Exception {
        Map<String, String> params = new TreeMap<>();
        params.put("AccessKeyId", accessKeyId);
        params.put("Action", "dypns".equals(api) ? "SendSmsVerifyCode" : "SendSms");
        params.put("Format", "JSON");
        params.put("SignatureMethod", "HMAC-SHA1");
        params.put("SignatureNonce", UUID.randomUUID().toString());
        params.put("SignatureVersion", "1.0");
        params.put("Timestamp", ZonedDateTime.now(ZoneOffset.UTC).format(TS));
        params.put("Version", "2017-05-25");
        params.put("RegionId", regionId);
        params.put("SignName", signName);
        params.put("TemplateCode", templateCode);
        if ("dypns".equals(api)) {
            params.put("PhoneNumber", phone);
            params.put("TemplateParam", mapper.writeValueAsString(Map.of("code", code, "min", String.valueOf(codeTtlSeconds / 60))));
            params.put("CodeLength", "6");
            params.put("ValidTime", String.valueOf(codeTtlSeconds));
            params.put("Interval", String.valueOf(intervalSeconds));
            params.put("ReturnVerifyCode", "false");
        } else {
            params.put("PhoneNumbers", phone);
            params.put("TemplateParam", mapper.writeValueAsString(Map.of("code", code)));
        }

        String signature = AliyunRpcSigner.sign(params, accessKeySecret, "GET");
        Map<String, String> signed = new LinkedHashMap<>(params);
        signed.put("Signature", signature);
        URI uri = URI.create(endpoint + "?" + AliyunRpcSigner.canonicalQuery(signed));
        HttpRequest request = HttpRequest.newBuilder(uri).timeout(Duration.ofSeconds(10)).GET().build();
        HttpResponse<String> response = client.send(request, HttpResponse.BodyHandlers.ofString());
        return mapper.readTree(response.body());
    }

    private static String describe(String code, String message) {
        if ("isv.BUSINESS_LIMIT_CONTROL".equals(code)) {
            return "发送过于频繁，请稍后再试";
        }
        if ("isv.AMOUNT_NOT_ENOUGH".equals(code)) {
            return "短信余量不足，请充值";
        }
        if ("isv.SMS_SIGNATURE_ILLEGAL".equals(code) || "isv.SIGN_NAME_ILLEGAL".equals(code)) {
            return "签名不可用，请检查 ALIYUN_SMS_SIGN_NAME";
        }
        if ("isv.SMS_TEMPLATE_ILLEGAL".equals(code)) {
            return "模板不可用，请检查 ALIYUN_SMS_TEMPLATE_CODE";
        }
        if (code != null && code.startsWith("InvalidAccessKeyId")) {
            return "AccessKey 无效，请检查账号与地域";
        }
        if (code != null && code.contains("SignatureDoesNotMatch")) {
            return "签名校验失败，请检查 AccessKeySecret";
        }
        return message == null || message.isBlank() ? "服务商返回 " + code : message;
    }

    /** 将四位十六进制 Unicode 转义序列还原为中文（已解码的文本原样返回）。 */
    private static String decodeUnicodeEscapes(String value) {
        if (value == null || !value.contains("\\u")) {
            return value;
        }
        StringBuilder out = new StringBuilder(value.length());
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            if (c == '\\' && i + 5 < value.length() && value.charAt(i + 1) == 'u') {
                try {
                    out.append((char) Integer.parseInt(value.substring(i + 2, i + 6), 16));
                    i += 5;
                    continue;
                } catch (NumberFormatException ignored) {
                    // 非合法转义，按原字符输出
                }
            }
            out.append(c);
        }
        return out.toString();
    }

    private static boolean isBlank(String value) {
        return value == null || value.isBlank();
    }

    private static String mask(String phone) {
        if (phone == null || phone.length() < 7) {
            return "***";
        }
        return phone.substring(0, 3) + "****" + phone.substring(phone.length() - 4);
    }
}
