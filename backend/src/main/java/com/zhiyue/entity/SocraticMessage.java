package com.zhiyue.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

@Data
@TableName("socratic_message")
public class SocraticMessage {

    @TableId(type = IdType.AUTO)
    private Long id;
    private Long userId;
    private Long questionId;
    private String role;
    private Integer step;
    private String content;
    private String questionPrompt;
    private String citationsJson;
    private Integer spoilerFree;
    private String model;
    private LocalDateTime createdAt;
}
