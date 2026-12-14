package com.zhiyue.dto;

import java.util.List;
import java.util.Map;

public record MasteryOverview(
        List<Bucket> distribution,
        List<WeakPoint> weakTop,
        List<Map<String, Object>> errorTypes,
        /** 真实到期复习条数；前端此前没有该字段只能用薄弱点数量顶替，导致看板与复习页数字对不上 */
        int dueReviewCount
) {

    public record Bucket(String range, long count) {
    }

    public record WeakPoint(String kpCode, String name, double mastery, double priority,
                            double examWeight, String chapter) {
    }
}
