package com.zhiyue.controller;

import com.zhiyue.common.ApiResponse;
import com.zhiyue.dto.RateRequest;
import com.zhiyue.dto.ReviewItemView;
import com.zhiyue.service.FsrsService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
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
    public ApiResponse<List<ReviewItemView>> today() {
        return ApiResponse.ok(fsrsService.today());
    }

    @PostMapping("/{id}/rate")
    public ApiResponse<ReviewItemView> rate(@PathVariable Long id, @RequestBody RateRequest request) {
        return ApiResponse.ok(fsrsService.rate(id, request.rating()));
    }
}
