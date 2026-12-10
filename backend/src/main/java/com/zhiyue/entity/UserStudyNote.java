package com.zhiyue.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

@Data
@TableName("user_study_note")
public class UserStudyNote {

    @TableId(type = IdType.AUTO)
    private Long id;
    private Long userId;
    private String noteKey;
    private String kpCode;
    private Long questionId;
    private String title;
    private String content;
    private String source;
    private LocalDateTime createdAt;
    private LocalDateTime updatedAt;
}
