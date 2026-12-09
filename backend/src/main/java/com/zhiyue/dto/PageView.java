package com.zhiyue.dto;

public record PageView(
        Integer pageNo,
        String rawImagePath,
        String processedImagePath,
        String layoutType,
        Integer rawWidth,
        Integer rawHeight,
        Integer processedWidth,
        Integer processedHeight,
        Double avgConfidence
) {
}
