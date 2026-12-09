package com.zhiyue.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableLogic;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

@Data
@TableName("parse_task")
public class ParseTask {

    @TableId(type = IdType.AUTO)
    private Long id;
    private String taskNo;
    private String traceId;
    private Long userId;
    private Long fileId;
    private String subject;
    private String pageRange;
    private String status;
    private String stage;
    private Integer progress;
    private Integer retryCount;
    private String idempotentKey;
    private String pipelineVersion;
    private String errorMsg;
    @TableLogic
    private Integer deleted;
    private LocalDateTime createdAt;
    private LocalDateTime updatedAt;
    private LocalDateTime finishedAt;
}
