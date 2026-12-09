package com.zhiyue.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableLogic;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

@Data
@TableName("variant_question")
public class VariantQuestion {

    @TableId(type = IdType.AUTO)
    private Long id;
    private Long userId;
    private Long taskId;
    private Long questionId;
    private String kpCode;
    private BigDecimal difficulty;
    private String stem;
    private String options;
    private String answer;
    private String explanation;
    private LocalDateTime createdAt;
}
