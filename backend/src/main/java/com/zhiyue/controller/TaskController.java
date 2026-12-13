package com.zhiyue.controller;

import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import com.zhiyue.common.ApiResponse;
import com.zhiyue.common.BizException;
import com.zhiyue.common.UserContext;
import com.zhiyue.dto.CreateTaskRequest;
import com.zhiyue.dto.TaskDetailResponse;
import com.zhiyue.dto.TaskResponse;
import com.zhiyue.service.TaskService;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/tasks")
public class TaskController {

    private final TaskService taskService;

    public TaskController(TaskService taskService) {
        this.taskService = taskService;
    }

    @PostMapping
    public ApiResponse<TaskResponse> create(@Valid @RequestBody CreateTaskRequest request) {
        Long userId = requireLogin();
        return ApiResponse.ok(taskService.create(userId, request.fileId(), request.subject(), request.pageRange(), request.parseMode()));
    }

    @GetMapping
    public ApiResponse<Page<TaskResponse>> list(@RequestParam(defaultValue = "1") int page,
                                                @RequestParam(defaultValue = "10") int size,
                                                @RequestParam(required = false) String status,
                                                @RequestParam(required = false) String subject) {
        requireLogin();
        int safePage = Math.max(1, page);
        int safeSize = Math.max(1, Math.min(size, 50));
        return ApiResponse.ok(taskService.list(safePage, safeSize, status, subject));
    }

    @GetMapping("/{id}")
    public ApiResponse<TaskDetailResponse> detail(@PathVariable Long id) {
        requireLogin();
        return ApiResponse.ok(taskService.detail(id));
    }

    @PostMapping("/{id}/retry")
    public ApiResponse<TaskResponse> retry(@PathVariable Long id) {
        requireLogin();
        return ApiResponse.ok(taskService.retry(id));
    }

    @PostMapping("/{id}/reanalyze")
    public ApiResponse<TaskResponse> reanalyze(@PathVariable Long id) {
        requireLogin();
        return ApiResponse.ok(taskService.reanalyze(id));
    }

    @DeleteMapping("/{id}")
    public ApiResponse<Void> delete(@PathVariable Long id) {
        requireLogin();
        taskService.delete(id);
        return ApiResponse.ok(null);
    }

    private Long requireLogin() {
        Long userId = UserContext.getUserId();
        if (userId == null) {
            throw new BizException(401, "未登录");
        }
        return userId;
    }
}
