package com.zhiyue.controller;

import com.zhiyue.common.ApiResponse;
import com.zhiyue.dto.EnqueueReviewRequest;
import com.zhiyue.dto.RateRequest;
import com.zhiyue.dto.ReviewEnqueueResponse;
import com.zhiyue.dto.ReviewItemView;
import com.zhiyue.service.FsrsService;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

@RestController
@RequestMapping("/api/review")
public class ReviewController {

    private final FsrsService fsrsService;

    public ReviewController(FsrsService fsrsService) {
        this.fsrsService = fsrsService;
    }

    @GetMapping("/today")
    public ApiResponse<List<ReviewItemView>> today(@RequestParam(required = false) String subject) {
        return ApiResponse.ok(fsrsService.today(subject));
    }

    @PostMapping("/enqueue")
    public ApiResponse<ReviewEnqueueResponse> enqueue(@Valid @RequestBody EnqueueReviewRequest request) {
        return ApiResponse.ok(fsrsService.enqueue(request.questionId()));
    }

    @PostMapping("/{id}/rate")
    public ApiResponse<ReviewItemView> rate(@PathVariable Long id, @RequestBody RateRequest request) {
        return ApiResponse.ok(fsrsService.rate(id, request.rating()));
    }
}
