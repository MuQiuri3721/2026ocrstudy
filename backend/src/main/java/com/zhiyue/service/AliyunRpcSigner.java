package com.zhiyue.service;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

/**
 * 阿里云 RPC 风格接口签名（SendSms / 2017-05-25）。
 * 规则：参数按 key 字典序 → RFC3986 编码 → canonicalizedQueryString →
 * StringToSign = GET&%2F&percentEncode(canonicalized) → HMAC-SHA1(secret + "&") → Base64。
 */
public final class AliyunRpcSigner {

    private AliyunRpcSigner() {
    }

    public static String canonicalQuery(Map<String, String> params) {
        Map<String, String> sorted = new TreeMap<>(params);
        return sorted.entrySet().stream()
                .map(entry -> percentEncode(entry.getKey()) + "=" + percentEncode(entry.getValue()))
                .collect(Collectors.joining("&"));
    }

    public static String sign(Map<String, String> params, String accessKeySecret, String httpMethod) {
        String canonical = canonicalQuery(params);
        String stringToSign = httpMethod.toUpperCase() + "&" + percentEncode("/") + "&" + percentEncode(canonical);
        try {
            Mac mac = Mac.getInstance("HmacSHA1");
            mac.init(new SecretKeySpec((accessKeySecret + "&").getBytes(StandardCharsets.UTF_8), "HmacSHA1"));
            byte[] digest = mac.doFinal(stringToSign.getBytes(StandardCharsets.UTF_8));
            return Base64.getEncoder().encodeToString(digest);
        } catch (Exception ex) {
            throw new IllegalStateException("阿里云签名失败: " + ex.getMessage(), ex);
        }
    }

    /** RFC3986：空格 → %20，* → %2A，~ 保持原样，其余按 UTF-8 百分号编码。 */
    public static String percentEncode(String value) {
        String encoded = URLEncoder.encode(value == null ? "" : value, StandardCharsets.UTF_8);
        return encoded.replace("+", "%20").replace("*", "%2A").replace("%7E", "~");
    }
}
