package com.zhiyue.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.zhiyue.common.BizException;
import com.zhiyue.common.UserContext;
import com.zhiyue.dto.ChatMessageView;
import com.zhiyue.dto.ChatThreadRequest;
import com.zhiyue.dto.ChatThreadView;
import com.zhiyue.entity.ChatMessage;
import com.zhiyue.entity.ChatThread;
import com.zhiyue.mapper.ChatMessageMapper;
import com.zhiyue.mapper.ChatThreadMapper;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;

@Service
public class ChatHistoryService {

    private static final int MAX_THREADS = 50;
    private static final int DEFAULT_TITLE_LENGTH = 24;

    private final ChatThreadMapper threadMapper;
    private final ChatMessageMapper messageMapper;
    private final ObjectMapper objectMapper;

    public ChatHistoryService(ChatThreadMapper threadMapper, ChatMessageMapper messageMapper,
                              ObjectMapper objectMapper) {
        this.threadMapper = threadMapper;
        this.messageMapper = messageMapper;
        this.objectMapper = objectMapper;
    }

    public List<ChatThreadView> listThreads() {
        List<ChatThread> threads = threadMapper.selectList(new LambdaQueryWrapper<ChatThread>()
                .orderByDesc(ChatThread::getUpdatedAt)
                .last("LIMIT " + MAX_THREADS));
        List<ChatThreadView> views = new ArrayList<>(threads.size());
        for (ChatThread thread : threads) {
            Long count = messageMapper.selectCount(new LambdaQueryWrapper<ChatMessage>()
                    .eq(ChatMessage::getThreadId, thread.getId()));
            views.add(new ChatThreadView(thread.getId(), thread.getTitle(), thread.getMode(),
                    count == null ? 0 : count.intValue(), thread.getUpdatedAt()));
        }
        return views;
    }

    public ChatThreadView create(ChatThreadRequest request) {
        LocalDateTime now = LocalDateTime.now();
        ChatThread thread = new ChatThread();
        thread.setUserId(UserContext.getUserId());
        thread.setTitle(normalizeTitle(request == null ? null : request.title()));
        thread.setMode(normalizeMode(request == null ? null : request.mode()));
        thread.setCreatedAt(now);
        thread.setUpdatedAt(now);
        threadMapper.insert(thread);
        return new ChatThreadView(thread.getId(), thread.getTitle(), thread.getMode(), 0, thread.getUpdatedAt());
    }

    public ChatThreadView update(Long id, ChatThreadRequest request) {
        ChatThread thread = requireThread(id);
        if (request != null && request.title() != null && !request.title().isBlank()) {
            thread.setTitle(normalizeTitle(request.title()));
        }
        if (request != null && request.mode() != null && !request.mode().isBlank()) {
            thread.setMode(normalizeMode(request.mode()));
        }
        thread.setUpdatedAt(LocalDateTime.now());
        threadMapper.updateById(thread);
        Long count = messageMapper.selectCount(new LambdaQueryWrapper<ChatMessage>()
                .eq(ChatMessage::getThreadId, id));
        return new ChatThreadView(thread.getId(), thread.getTitle(), thread.getMode(),
                count == null ? 0 : count.intValue(), thread.getUpdatedAt());
    }

    @Transactional
    public int delete(Long id) {
        requireThread(id);
        Long messages = messageMapper.selectCount(new LambdaQueryWrapper<ChatMessage>()
                .eq(ChatMessage::getThreadId, id));
        messageMapper.delete(new LambdaQueryWrapper<ChatMessage>().eq(ChatMessage::getThreadId, id));
        threadMapper.deleteById(id);
        return (messages == null ? 0 : messages.intValue()) + 1;
    }

    public List<ChatMessageView> listMessages(Long threadId) {
        requireThread(threadId);
        List<ChatMessage> messages = messageMapper.selectList(new LambdaQueryWrapper<ChatMessage>()
                .eq(ChatMessage::getThreadId, threadId)
                .orderByAsc(ChatMessage::getId));
        return messages.stream().map(this::toView).toList();
    }

    /** 保存一轮问答；对话不存在时返回 false，不影响主对话链路。 */
    @Transactional(rollbackFor = Exception.class)
    public boolean appendExchange(Long threadId, String userContent, Map<String, Object> reply) {
        ChatThread thread = threadMapper.selectById(threadId);
        if (thread == null || reply == null) {
            return false;
        }
        LocalDateTime now = LocalDateTime.now();
        String question = userContent == null ? "" : userContent.trim();

        ChatMessage userMessage = new ChatMessage();
        userMessage.setUserId(thread.getUserId());
        userMessage.setThreadId(threadId);
        userMessage.setRole("user");
        userMessage.setContent(question);
        userMessage.setMode(thread.getMode());
        userMessage.setGrounded(0);
        userMessage.setCreatedAt(now);
        messageMapper.insert(userMessage);

        ChatMessage assistant = new ChatMessage();
        assistant.setUserId(thread.getUserId());
        assistant.setThreadId(threadId);
        assistant.setRole("assistant");
        assistant.setContent(Objects.toString(reply.get("reply"), ""));
        assistant.setMode(normalizeMode(Objects.toString(reply.get("mode"), thread.getMode())));
        assistant.setModel(reply.get("model") == null ? null : String.valueOf(reply.get("model")));
        assistant.setCitationsJson(writeJson(reply.get("citations")));
        assistant.setGrounded(Boolean.TRUE.equals(reply.get("grounded")) ? 1 : 0);
        assistant.setCreatedAt(now);
        messageMapper.insert(assistant);

        if (thread.getTitle() == null || thread.getTitle().isBlank() || "新对话".equals(thread.getTitle())) {
            thread.setTitle(titleFrom(question));
        }
        thread.setMode(assistant.getMode());
        thread.setUpdatedAt(now);
        threadMapper.updateById(thread);
        return true;
    }

    private ChatThread requireThread(Long id) {
        if (id == null) {
            throw new BizException(400, "对话 id 不能为空");
        }
        ChatThread thread = threadMapper.selectById(id);
        if (thread == null) {
            throw new BizException(404, "对话不存在");
        }
        return thread;
    }

    private ChatMessageView toView(ChatMessage message) {
        return new ChatMessageView(message.getId(), message.getRole(), message.getContent(),
                message.getMode(), message.getModel(), readCitations(message.getCitationsJson()),
                message.getGrounded() != null && message.getGrounded() == 1, message.getCreatedAt());
    }

    private List<String> readCitations(String json) {
        if (json == null || json.isBlank()) {
            return List.of();
        }
        try {
            JsonNode root = objectMapper.readTree(json);
            List<String> codes = new ArrayList<>();
            if (root.isArray()) {
                root.forEach(node -> codes.add(node.asText()));
            }
            return codes;
        } catch (Exception ex) {
            return List.of();
        }
    }

    private String writeJson(Object value) {
        if (value == null) {
            return "[]";
        }
        try {
            return objectMapper.writeValueAsString(value);
        } catch (Exception ex) {
            return "[]";
        }
    }

    private String normalizeTitle(String title) {
        String text = title == null ? "" : title.trim();
        if (text.isEmpty()) {
            return "新对话";
        }
        return text.length() > DEFAULT_TITLE_LENGTH ? text.substring(0, DEFAULT_TITLE_LENGTH) : text;
    }

    private String normalizeMode(String mode) {
        return "socratic".equalsIgnoreCase(mode == null ? "" : mode) ? "socratic" : "direct";
    }

    private String titleFrom(String question) {
        String text = question == null ? "" : question.trim();
        if (text.isEmpty()) {
            return "新对话";
        }
        return text.length() > DEFAULT_TITLE_LENGTH ? text.substring(0, DEFAULT_TITLE_LENGTH) : text;
    }
}
