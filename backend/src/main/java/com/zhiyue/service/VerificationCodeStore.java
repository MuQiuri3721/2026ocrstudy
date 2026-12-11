package com.zhiyue.service;

import java.time.Duration;

/**
 * 验证码存储抽象：生产用 Redis，测试/演示用内存实现，避免单测依赖外部服务。
 */
public interface VerificationCodeStore {

    void put(String key, String value, Duration ttl);

    String get(String key);

    void delete(String key);

    /**
     * 自增计数（用于短信频控）。首次写入时设置 TTL，之后沿用原 TTL。
     * 返回自增后的值。
     */
    long increment(String key, Duration ttl);
}
