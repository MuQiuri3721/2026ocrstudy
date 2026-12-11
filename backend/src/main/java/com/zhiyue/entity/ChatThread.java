package com.zhiyue.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

@Data
@TableName("chat_thread")
public class ChatThread {

    @TableId(type = IdType.AUTO)
    private Long id;
    private Long userId;
    private String title;
    private String mode;
    private LocalDateTime createdAt;
    private LocalDateTime updatedAt;
}
