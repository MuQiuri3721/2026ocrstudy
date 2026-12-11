package com.zhiyue.dto;

import java.math.BigDecimal;
import java.util.List;

public record QuestionView(
        Long id,
        String qid,
        String bbox,
        String bboxCoord,
        Integer pageNo,
        String stem,
        String originalStem,
        String answerText,
        String originalAnswer,
        String markType,
        BigDecimal score,
        BigDecimal fullScore,
        BigDecimal difficulty,
        BigDecimal ocrConfidence,
        Integer needsReview,
        Integer isReviewed,
        String source,
        List<String> kpCodes
) {
}
