package com.zhiyue.service;

import com.zhiyue.common.BizException;
import com.zhiyue.dto.LoginRequest;
import com.zhiyue.dto.RegisterRequest;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.test.context.ActiveProfiles;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

@SpringBootTest
@ActiveProfiles("test")
class AccountIdentifierCollisionTest {
    @Autowired private AuthService auth;
    @Autowired private JdbcTemplate jdbc;
    @Autowired private PasswordEncoder passwords;

    @BeforeEach
    void setup() {
        jdbc.update("DELETE FROM sys_user");
        jdbc.update("INSERT INTO sys_user(username,password,phone,status) VALUES ('alice',?,'13800138000',1)",
                passwords.encode("alice-password"));
        jdbc.update("INSERT INTO sys_user(username,password,phone,status) VALUES ('13800138000',?,'13900139000',1)",
                passwords.encode("bob-password"));
    }

    @AfterEach
    void cleanup() {
        // Shared in-memory H2: do not leak these fixtures into registration tests.
        jdbc.update("DELETE FROM sys_user WHERE username IN ('alice', '13800138000')");
    }

    @Test
    void legacyCollisionUsesPasswordToFindUniqueAccount() {
        assertEquals("alice", auth.login(new LoginRequest("13800138000", "alice-password")).username());
        assertEquals("13800138000", auth.login(new LoginRequest("13800138000", "bob-password")).username());
    }

    @Test
    void ambiguousLegacyCredentialsAreRejectedWithoutChoosingAnAccount() {
        jdbc.update("UPDATE sys_user SET password=?", passwords.encode("same-password"));
        BizException conflict = assertThrows(BizException.class,
                () -> auth.login(new LoginRequest("13800138000", "same-password")));
        assertEquals(409, conflict.getCode());
    }

    @Test
    void phoneFormatCannotBeRegisteredAsUsername() {
        BizException conflict = assertThrows(BizException.class, () -> auth.register(
                new RegisterRequest("13700137000", "password123", null, "13600136000", "000000")));
        assertEquals(400, conflict.getCode());
    }

    @Test
    void newPhoneCannotCollideWithLegacyUsername() {
        BizException conflict = assertThrows(BizException.class, () -> auth.register(
                new RegisterRequest("charlie", "password123", null, "13800138000", "000000")));
        assertEquals(409, conflict.getCode());
    }
}
