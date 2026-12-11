package com.zhiyue.controller;

import com.zhiyue.common.ApiResponse;
import com.zhiyue.dto.ChatMessageView;
import com.zhiyue.dto.ChatThreadRequest;
import com.zhiyue.dto.ChatThreadView;
import com.zhiyue.service.ChatHistoryService;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/chat/threads")
public class ChatHistoryController {

    private final ChatHistoryService chatHistoryService;

    public ChatHistoryController(ChatHistoryService chatHistoryService) {
        this.chatHistoryService = chatHistoryService;
    }

    @GetMapping
    public ApiResponse<List<ChatThreadView>> list() {
        return ApiResponse.ok(chatHistoryService.listThreads());
    }

    @PostMapping
    public ApiResponse<ChatThreadView> create(@RequestBody(required = false) ChatThreadRequest request) {
        return ApiResponse.ok(chatHistoryService.create(request));
    }

    @PatchMapping("/{id}")
    public ApiResponse<ChatThreadView> update(@PathVariable Long id,
                                              @RequestBody(required = false) ChatThreadRequest request) {
        return ApiResponse.ok(chatHistoryService.update(id, request));
    }

    @DeleteMapping("/{id}")
    public ApiResponse<Map<String, Integer>> delete(@PathVariable Long id) {
        return ApiResponse.ok(Map.of("deleted", chatHistoryService.delete(id)));
    }

    @GetMapping("/{id}/messages")
    public ApiResponse<List<ChatMessageView>> messages(@PathVariable Long id) {
        return ApiResponse.ok(chatHistoryService.listMessages(id));
    }
}
