package com.zhiyue.service;

import com.zhiyue.common.BizException;
import com.zhiyue.dto.AuthResponse;
import com.zhiyue.dto.RegisterRequest;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.when;

@SpringBootTest
@ActiveProfiles("test")
class ConcurrentRegistrationTest {

    @Autowired
    private AuthService authService;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @MockBean
    private VerificationCodeStore codeStore;

    @BeforeEach
    void setUp() {
        jdbcTemplate.update("DELETE FROM sys_user WHERE username = 'race_user'");
        when(codeStore.get(anyString())).thenReturn("0");
    }

    @Test
    void tenConcurrentRegistrationsCreateExactlyOneAccount() throws Exception {
        int threads = 10;
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        CountDownLatch ready = new CountDownLatch(threads);
        CountDownLatch start = new CountDownLatch(1);
        List<Future<String>> futures = new ArrayList<>();
        for (int index = 0; index < threads; index++) {
            futures.add(pool.submit(() -> {
                ready.countDown();
                start.await();
                try {
                    AuthResponse response = authService.register(new RegisterRequest(
                            "race_user", "password123", "race@example.com",
                            "captcha-1", "0", "0"));
                    return "OK:" + response.userId();
                } catch (BizException ex) {
                    return "BIZ:" + ex.getCode();
                }
            }));
        }

        assertTrue(ready.await(10, TimeUnit.SECONDS));
        start.countDown();
        List<String> results = new ArrayList<>();
        for (Future<String> future : futures) {
            results.add(future.get(30, TimeUnit.SECONDS));
        }
        pool.shutdownNow();

        long success = results.stream().filter(result -> result.startsWith("OK:")).count();
        long rejected = results.stream().filter(result -> result.startsWith("BIZ:400")).count();
        assertEquals(1, success, results.toString());
        assertEquals(threads - 1, rejected, results.toString());

        Integer count = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM sys_user WHERE username = 'race_user'", Integer.class);
        assertEquals(1, count);
    }
}
