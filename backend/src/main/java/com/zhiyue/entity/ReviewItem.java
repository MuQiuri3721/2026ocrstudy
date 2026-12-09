package com.zhiyue.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableLogic;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

@Data
@TableName("review_item")
public class ReviewItem {

    @TableId(type = IdType.AUTO)
    private Long id;
    private Long userId;
    private Long questionId;
    private String state;
    private BigDecimal stability;
    private BigDecimal difficulty;
    private LocalDateTime dueAt;
    private LocalDateTime lastReview;
    private Integer lastRating;
    private Integer reps;
    private Integer lapses;
}
