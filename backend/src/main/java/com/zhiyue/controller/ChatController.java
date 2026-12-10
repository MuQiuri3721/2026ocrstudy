package com.zhiyue.controller;

import com.zhiyue.common.ApiResponse;
import com.zhiyue.common.BizException;
import com.zhiyue.service.AiClient;
import org.slf4j.MDC;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

/**
 * 学科 AI 对话：无状态转发到 Python 内部接口，线程历史由前端本地保存。
 * 这样不引入新的用户数据表，也不会把对话内容长期留在服务端。
 */
@RestController
@RequestMapping("/api")
public class ChatController {

    private static final int MAX_MESSAGES = 12;
    private static final int MAX_CONTENT_CHARS = 2000;

    private final AiClient aiClient;

    public ChatController(AiClient aiClient) {
        this.aiClient = aiClient;
    }

    @PostMapping("/chat")
    public ApiResponse<Map<String, Object>> chat(@RequestBody(required = false) Map<String, Object> body) {
        if (body == null) {
            throw new BizException(400, "请求体不能为空");
        }
        String mode = "socratic".equalsIgnoreCase(Objects.toString(body.get("mode"), "direct"))
                ? "socratic" : "direct";
        String subject = Objects.toString(body.get("subject"), "math_high");
        Object rawMessages = body.get("messages");
        if (!(rawMessages instanceof List<?> list) || list.isEmpty()) {
            throw new BizException(400, "messages 不能为空");
        }

        List<Map<String, String>> messages = new ArrayList<>();
        int start = Math.max(0, list.size() - MAX_MESSAGES);
        for (int i = start; i < list.size(); i++) {
            if (!(list.get(i) instanceof Map<?, ?> item)) {
                continue;
            }
            String role = "assistant".equals(Objects.toString(item.get("role"), "user")) ? "assistant" : "user";
            String content = Objects.toString(item.get("content"), "").trim();
            if (content.isEmpty()) {
                continue;
            }
            if (content.length() > MAX_CONTENT_CHARS) {
                content = content.substring(0, MAX_CONTENT_CHARS);
            }
            messages.add(Map.of("role", role, "content", content));
        }
        if (messages.isEmpty()) {
            throw new BizException(400, "没有有效的对话内容");
        }

        Map<String, Object> payload = new HashMap<>();
        payload.put("mode", mode);
        payload.put("subject", subject);
        payload.put("messages", messages);

        Map<String, Object> reply = aiClient.chat(payload, MDC.get("traceId"));
        if (reply == null) {
            throw new BizException(503, "AI 对话服务暂不可用，请稍后重试");
        }
        return ApiResponse.ok(reply);
    }
}
