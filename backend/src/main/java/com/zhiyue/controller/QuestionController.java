package com.zhiyue.controller;

import com.zhiyue.common.ApiResponse;
import com.zhiyue.dto.QuestionView;
import com.zhiyue.dto.UpdateQuestionRequest;
import com.zhiyue.service.QuestionService;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

@RestController
@RequestMapping("/api")
public class QuestionController {

    private final QuestionService questionService;

    public QuestionController(QuestionService questionService) {
        this.questionService = questionService;
    }

    @GetMapping("/tasks/{taskId}/questions")
    public ApiResponse<List<QuestionView>> list(@PathVariable Long taskId) {
        return ApiResponse.ok(questionService.listByTask(taskId));
    }

    @PatchMapping("/questions/{id}")
    public ApiResponse<QuestionView> update(@PathVariable Long id,
                                            @Valid @RequestBody UpdateQuestionRequest request) {
        return ApiResponse.ok(questionService.update(id, request));
    }
}
