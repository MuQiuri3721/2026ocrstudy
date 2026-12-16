package com.zhiyue.security;

import io.jsonwebtoken.Claims;
import io.jsonwebtoken.Jwts;
import io.jsonwebtoken.security.Keys;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import javax.crypto.SecretKey;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Date;

@Service
public class JwtService {

    private final SecretKey key;
    private final long expireHours;

    public JwtService(@Value("${app.jwt.secret}") String secret,
                      @Value("${app.jwt.expire-hours}") long expireHours) {
        // 弱密钥等于没有鉴权：固定 demo/dev 前缀或过短的密钥任何人都能离线伪造 token
        String value = secret == null ? "" : secret.trim();
        boolean tooShort = value.getBytes(StandardCharsets.UTF_8).length < 32;
        boolean guessable = value.startsWith("dev_") || value.startsWith("demo_");
        if (tooShort || guessable) {
            throw new IllegalStateException(
                    "app.jwt.secret 不可用：必须由环境变量 JWT_SECRET 提供且不少于 32 字节（不得使用 dev_/demo_ 前缀）");
        }
        this.key = Keys.hmacShaKeyFor(value.getBytes(StandardCharsets.UTF_8));
        this.expireHours = expireHours;
    }

    public String issue(Long userId, String username) {
        Instant now = Instant.now();
        return Jwts.builder()
                .subject(String.valueOf(userId))
                .claim("username", username)
                .issuedAt(Date.from(now))
                .expiration(Date.from(now.plusSeconds(expireHours * 3600)))
                .signWith(key)
                .compact();
    }

    /** 校验失败返回 null，由调用方决定是否放行。 */
    public Claims verify(String token) {
        try {
            return Jwts.parser()
                    .verifyWith(key)
                    .build()
                    .parseSignedClaims(token)
                    .getPayload();
        } catch (Exception ex) {
            return null;
        }
    }
}
