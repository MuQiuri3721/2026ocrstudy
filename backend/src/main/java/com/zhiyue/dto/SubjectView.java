package com.zhiyue.dto;

public record SubjectView(
        String code,
        String name,
        String stage,
        String category,
        Integer kpCount,
        Integer chunkCount,
        Integer edgeCount,
        boolean hasMathFormula,
        String description,
        String sourceLicense,
        boolean enabled
) {
}
