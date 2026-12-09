package com.zhiyue.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableLogic;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

@Data
@TableName("analysis_result")
public class AnalysisResult {

    @TableId(type = IdType.AUTO)
    private Long id;
    private Long userId;
    private Long taskId;
    private String summary;
    private String weakPoints;
    private BigDecimal vlmTriggerRate;
    private BigDecimal citationViolationRate;
    private BigDecimal refusalRate;
    private String model;
    private String promptVer;
    private Integer tokenIn;
    private Integer tokenOut;
    private LocalDateTime createdAt;
}
