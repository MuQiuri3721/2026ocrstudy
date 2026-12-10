package com.zhiyue.controller;

import com.zhiyue.common.ApiResponse;
import com.zhiyue.dto.KpGraph;
import com.zhiyue.dto.KpNode;
import com.zhiyue.dto.MasteryOverview;
import com.zhiyue.dto.TrendPoint;
import com.zhiyue.service.KnowledgeService;
import com.zhiyue.service.MasteryService;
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

    public KnowledgeController(KnowledgeService knowledgeService, MasteryService masteryService) {
        this.knowledgeService = knowledgeService;
        this.masteryService = masteryService;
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
}
