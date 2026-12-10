package com.zhiyue.dto;

public record ReviewEnqueueResponse(
        boolean added,
        int totalDue,
        ReviewItemView reviewItem
) {
}
