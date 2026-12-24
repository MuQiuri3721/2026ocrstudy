package com.zhiyue.service;

import org.springframework.context.annotation.Profile;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;

import java.time.Duration;

@Component
@Profile("!test & !demo")
public class RedisCodeStore implements VerificationCodeStore {

    private final StringRedisTemplate redis;

    public RedisCodeStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    @Override
    public void put(String key, String value, Duration ttl) {
        redis.opsForValue().set(key, value, ttl);
    }

    @Override
    public String get(String key) {
        return redis.opsForValue().get(key);
    }

    @Override
    public void delete(String key) {
        redis.delete(key);
    }

    @Override
    public long increment(String key, Duration ttl) {
        Long value = redis.opsForValue().increment(key);
        if (value != null && (value == 1L || Long.valueOf(-1L).equals(redis.getExpire(key)))) {
            redis.expire(key, ttl);
        }
        return value == null ? 0L : value;
    }
}
