package com.zhiyue.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableLogic;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

@Data
@TableName("question")
public class Question {

    @TableId(type = IdType.AUTO)
    private Long id;
    private Long userId;
    private Long taskId;
    private Long pageId;
    private String qid;
    private String bbox;
    private String bboxCoord;
    private String stem;
    private String originalStem;
    private String options;
    private String answerText;
    private String originalAnswer;
    private String markType;
    private BigDecimal score;
    private BigDecimal fullScore;
    private BigDecimal difficulty;
    private BigDecimal ocrConfidence;
    private Integer needsReview;
    private Integer isReviewed;
    private LocalDateTime reviewedAt;
    private String source;
    private String vlmCandidateStem;
    private String vlmCandidateAnswer;
    private String reviewReason;
    private BigDecimal vlmEditRatio;
}
