package com.zhiyue.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableLogic;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

@Data
@TableName("task_dead_letter")
public class TaskDeadLetter {

    @TableId(type = IdType.AUTO)
    private Long id;
    private Long taskId;
    private String traceId;
    private String stage;
    private String errorStack;
    private String payload;
    private Integer retryCount;
    private Integer resolved;
    private LocalDateTime createdAt;
}
