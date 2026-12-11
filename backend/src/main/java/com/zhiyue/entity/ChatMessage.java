package com.zhiyue.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

@Data
@TableName("chat_message")
public class ChatMessage {

    @TableId(type = IdType.AUTO)
    private Long id;
    private Long userId;
    private Long threadId;
    private String role;
    private String content;
    private String mode;
    private String model;
    private String citationsJson;
    private Integer grounded;
    private LocalDateTime createdAt;
}
