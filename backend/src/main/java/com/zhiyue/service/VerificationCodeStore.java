package com.zhiyue.service;

import java.time.Duration;

/**
 * 验证码存储抽象：生产用 Redis，测试用内存实现，避免单测依赖外部服务。
 */
public interface VerificationCodeStore {

    void put(String key, String value, Duration ttl);

    String get(String key);

    void delete(String key);
}
