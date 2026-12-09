package com.zhiyue.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableLogic;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

@Data
@TableName("question_analysis")
public class QuestionAnalysis {

    @TableId(type = IdType.AUTO)
    private Long id;
    private Long userId;
    private Long taskId;
    private Long questionId;
    private String errorType;
    private String claimsJson;
    private String citationsJson;
    private String rootCauseChain;
    private BigDecimal minSupportSim;
    private Integer isRefused;
    private LocalDateTime createdAt;
}
