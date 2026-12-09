package com.zhiyue.dto;

import java.util.List;
import java.util.Map;

public record MasteryOverview(
        List<Bucket> distribution,
        List<WeakPoint> weakTop,
        List<Map<String, Object>> errorTypes
) {

    public record Bucket(String range, long count) {
    }

    public record WeakPoint(String kpCode, String name, double mastery, double priority,
                            double examWeight, String chapter) {
    }
}
