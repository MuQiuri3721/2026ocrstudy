package com.zhiyue.security;

import io.jsonwebtoken.Claims;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertNull;

class JwtServiceTest {

    private final JwtService service = new JwtService("test_secret_32_bytes_long_1234567890", 1);

    @Test
    void issueAndVerifyRoundtrip() {
        String token = service.issue(42L, "alice");
        Claims claims = service.verify(token);
        assertNotNull(claims);
        assertEquals("42", claims.getSubject());
        assertEquals("alice", claims.get("username", String.class));
    }

    @Test
    void tamperedTokenIsRejected() {
        String token = service.issue(42L, "alice");
        assertNull(service.verify(token + "x"));
    }
}
