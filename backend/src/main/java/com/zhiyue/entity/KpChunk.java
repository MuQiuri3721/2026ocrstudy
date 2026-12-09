package com.zhiyue.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableLogic;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

@Data
@TableName("kp_chunk")
public class KpChunk {

    @TableId(type = IdType.AUTO)
    private Long id;
    private String chunkCode;
    private String kpCode;
    private String content;
    private String chunkType;
    private String source;
}
