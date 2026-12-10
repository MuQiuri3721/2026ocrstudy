package com.zhiyue.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.time.LocalDateTime;

@Data
@TableName("study_plan_checkin")
public class StudyPlanCheckin {

    @TableId(type = IdType.AUTO)
    private Long id;
    private Long userId;
    private String subject;
    private Integer planDay;
    private Integer checked;
    private String note;
    private LocalDateTime updatedAt;
}
