package com.zhiyue.service;

import com.sun.net.httpserver.HttpServer;
import com.zhiyue.common.BizException;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class WebhookSmsSenderTest {

    private HttpServer server;
    private final AtomicInteger status = new AtomicInteger(200);
    private final AtomicReference<String> lastBody = new AtomicReference<>("");
    private final AtomicReference<String> lastAuth = new AtomicReference<>("");

    @BeforeEach
    void startServer() throws Exception {
        server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/", exchange -> {
            lastBody.set(new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8));
            String auth = exchange.getRequestHeaders().getFirst("Authorization");
            lastAuth.set(auth == null ? "" : auth);
            byte[] resp = "ok".getBytes(StandardCharsets.UTF_8);
            exchange.sendResponseHeaders(status.get(), resp.length);
            exchange.getResponseBody().write(resp);
            exchange.close();
        });
        server.start();
    }

    @AfterEach
    void stopServer() {
        if (server != null) {
            server.stop(0);
        }
    }

    private String url() {
        return "http://127.0.0.1:" + server.getAddress().getPort() + "/send";
    }

    @Test
    void blankUrlIsRejected() {
        WebhookSmsSender sender = new WebhookSmsSender("  ", "tok");
        assertEquals("webhook", sender.provider());
        BizException ex = assertThrows(BizException.class, () -> sender.send("13800138000", "123456"));
        assertTrue(ex.getMessage().contains("未配置"));
    }

    @Test
    void sendPostsJsonWithBearerToken() {
        WebhookSmsSender sender = new WebhookSmsSender(url(), "tok-1");
        sender.send("13800138000", "654321");
        assertEquals("Bearer tok-1", lastAuth.get());
        assertTrue(lastBody.get().contains("\"phone\":\"13800138000\""));
        assertTrue(lastBody.get().contains("\"code\":\"654321\""));
        assertTrue(lastBody.get().contains("\"scene\":\"register\""));
    }

    @Test
    void sendWithoutTokenOmitsAuthorizationHeader() {
        WebhookSmsSender sender = new WebhookSmsSender(url(), "");
        sender.send("13800138000", "654321");
        assertEquals("", lastAuth.get());
    }

    @Test
    void non2xxStatusIsReported() {
        status.set(503);
        WebhookSmsSender sender = new WebhookSmsSender(url(), "tok");
        BizException ex = assertThrows(BizException.class, () -> sender.send("13800138000", "123456"));
        assertTrue(ex.getMessage().contains("503"));
    }

    @Test
    void transportFailureIsWrapped() {
        WebhookSmsSender sender = new WebhookSmsSender("http://[::1", "tok");
        BizException ex = assertThrows(BizException.class, () -> sender.send("13800138000", "123456"));
        assertTrue(ex.getMessage().contains("暂不可用"));
    }
}
