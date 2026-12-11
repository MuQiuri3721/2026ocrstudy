package com.zhiyue.service;

import org.junit.jupiter.api.Test;

import java.util.Base64;
import java.util.LinkedHashMap;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class AliyunRpcSignerTest {

    @Test
    void percentEncodingFollowsRfc3986() {
        assertEquals("a%20b%2Ac~", AliyunRpcSigner.percentEncode("a b*c~"));
        assertEquals("%E4%B8%AD%E6%96%87", AliyunRpcSigner.percentEncode("中文"));
        assertEquals("2026-12-12T00%3A00%3A00Z", AliyunRpcSigner.percentEncode("2026-12-12T00:00:00Z"));
    }

    @Test
    void canonicalQuerySortsKeysAndEncodesValues() {
        Map<String, String> params = new LinkedHashMap<>();
        params.put("b", "2");
        params.put("a", "1 2");
        params.put("C", "+");
        assertEquals("C=%2B&a=1%202&b=2", AliyunRpcSigner.canonicalQuery(params));
    }

    @Test
    void signatureIsStableAndSha1Sized() {
        Map<String, String> params = new LinkedHashMap<>();
        params.put("Action", "SendSms");
        params.put("PhoneNumbers", "13800138000");
        params.put("TemplateParam", "{\"code\":\"123456\"}");

        String first = AliyunRpcSigner.sign(params, "test-secret", "GET");
        String second = AliyunRpcSigner.sign(params, "test-secret", "GET");

        assertEquals(first, second);
        assertEquals(20, Base64.getDecoder().decode(first).length, "HMAC-SHA1 应为 20 字节");
        assertNotEquals(first, AliyunRpcSigner.sign(params, "other-secret", "GET"));
        assertTrue(first.length() > 20);
    }
}
