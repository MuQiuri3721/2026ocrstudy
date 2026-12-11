package com.zhiyue.controller;

import com.zhiyue.common.ApiResponse;
import com.zhiyue.dto.KpGraph;
import com.zhiyue.dto.KpNode;
import com.zhiyue.dto.KpPrediction;
import com.zhiyue.dto.MasteryOverview;
import com.zhiyue.dto.TrendPoint;
import com.zhiyue.dto.WhatIfResult;
import com.zhiyue.service.KnowledgeService;
import com.zhiyue.service.MasteryService;
import com.zhiyue.service.PredictionService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

@RestController
@RequestMapping("/api")
public class KnowledgeController {

    private final KnowledgeService knowledgeService;
    private final MasteryService masteryService;
    private final PredictionService predictionService;

    public KnowledgeController(KnowledgeService knowledgeService, MasteryService masteryService,
                               PredictionService predictionService) {
        this.knowledgeService = knowledgeService;
        this.masteryService = masteryService;
        this.predictionService = predictionService;
    }

    @GetMapping("/kp/{code}")
    public ApiResponse<KpNode> detail(@PathVariable String code) {
        return ApiResponse.ok(knowledgeService.detail(code));
    }

    @GetMapping("/kp/{code}/prerequisites")
    public ApiResponse<KpGraph> prerequisites(@PathVariable String code,
                                              @RequestParam(defaultValue = "3") int depth) {
        return ApiResponse.ok(knowledgeService.prerequisites(code, depth));
    }

    @GetMapping("/mastery/overview")
    public ApiResponse<MasteryOverview> overview(@RequestParam(required = false) String subject) {
        return ApiResponse.ok(masteryService.overview(subject));
    }

    @GetMapping("/mastery/trend")
    public ApiResponse<List<TrendPoint>> trend(@RequestParam(required = false) String subject) {
        return ApiResponse.ok(masteryService.trend(subject));
    }

    @GetMapping("/mastery/prediction")
    public ApiResponse<KpPrediction> prediction(@RequestParam(required = false) String subject) {
        return ApiResponse.ok(predictionService.predict(subject));
    }

    @GetMapping("/mastery/what-if/{code}")
    public ApiResponse<WhatIfResult> whatIf(@PathVariable String code) {
        return ApiResponse.ok(predictionService.whatIf(code));
    }
}
