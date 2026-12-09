package com.zhiyue.service;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.HexFormat;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class AiClientTest {

    private static final String SECRET = "test-secret";

    private final AiClient client = new AiClient("http://localhost:8000", SECRET, new ObjectMapper());

    @Test
    void verifyAcceptsValidSignature() throws Exception {
        byte[] body = "{\"taskNo\":\"T1\"}".getBytes(StandardCharsets.UTF_8);
        String timestamp = String.valueOf(Instant.now().getEpochSecond());
        assertTrue(client.verify(timestamp, body, hmac(timestamp, body)));
    }

    @Test
    void verifyRejectsTamperedBody() throws Exception {
        byte[] body = "{\"taskNo\":\"T1\"}".getBytes(StandardCharsets.UTF_8);
        String timestamp = String.valueOf(Instant.now().getEpochSecond());
        String signature = hmac(timestamp, body);
        assertFalse(client.verify(timestamp, "{\"taskNo\":\"T2\"}".getBytes(StandardCharsets.UTF_8), signature));
    }

    @Test
    void verifyRejectsExpiredTimestamp() throws Exception {
        byte[] body = "{}".getBytes(StandardCharsets.UTF_8);
        String oldTimestamp = String.valueOf(Instant.now().getEpochSecond() - 1000);
        assertFalse(client.verify(oldTimestamp, body, hmac(oldTimestamp, body)));
    }

    private String hmac(String timestamp, byte[] body) throws Exception {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(SECRET.getBytes(StandardCharsets.UTF_8), "HmacSHA256"));
        mac.update((timestamp + "\n").getBytes(StandardCharsets.UTF_8));
        return HexFormat.of().formatHex(mac.doFinal(body));
    }
}
