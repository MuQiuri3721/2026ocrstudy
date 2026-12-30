package com.zhiyue.controller;

import com.zhiyue.common.ApiResponse;
import com.zhiyue.service.GrowthAnalyticsService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

/**
 * Wave 7 深度学情分析：多卷横向成长对比与学习活跃度热力图。
 */
@RestController
@RequestMapping("/api/analytics")
public class GrowthAnalyticsController {

    private final GrowthAnalyticsService analyticsService;

    public GrowthAnalyticsController(GrowthAnalyticsService analyticsService) {
        this.analyticsService = analyticsService;
    }

    @GetMapping("/exam-comparison")
    public ApiResponse<Map<String, Object>> examComparison(
            @RequestParam(value = "subject", required = false) String subject) {
        return ApiResponse.ok(analyticsService.examComparison(subject));
    }

    @GetMapping("/study-heatmap")
    public ApiResponse<Map<String, Object>> studyHeatmap(
            @RequestParam(value = "days", defaultValue = "90") int days,
            @RequestParam(value = "subject", required = false) String subject) {
        return ApiResponse.ok(analyticsService.studyHeatmap(days, subject));
    }
}
