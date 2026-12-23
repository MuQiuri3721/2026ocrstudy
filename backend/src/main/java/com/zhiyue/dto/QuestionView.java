package com.zhiyue.dto;

import java.math.BigDecimal;
import java.util.List;

public record QuestionView(
        Long id,
        Long taskId,
        String qid,
        String bbox,
        String bboxCoord,
        Integer pageNo,
        /** 题框所在页图的像素宽高：前端据此把绝对坐标换算成 0..1，避免不同纸张尺寸下题框下移 */
        Integer pageWidth,
        Integer pageHeight,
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
        List<String> kpCodes,
        String vlmCandidateStem,
        String vlmCandidateAnswer,
        String reviewReason,
        BigDecimal vlmEditRatio
) {
}
