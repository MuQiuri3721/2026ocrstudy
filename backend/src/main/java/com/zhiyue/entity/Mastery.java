package com.zhiyue.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableLogic;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

@Data
@TableName("mastery")
public class Mastery {

    @TableId(type = IdType.AUTO)
    private Long id;
    private Long userId;
    private String kpCode;
    private BigDecimal score;
    private BigDecimal evidence;
    private String evidenceStatus;
    private LocalDateTime updatedAt;
}
