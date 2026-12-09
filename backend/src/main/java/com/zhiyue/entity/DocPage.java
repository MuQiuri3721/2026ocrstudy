package com.zhiyue.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableLogic;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

@Data
@TableName("doc_page")
public class DocPage {

    @TableId(type = IdType.AUTO)
    private Long id;
    private Long userId;
    private Long taskId;
    private Integer pageNo;
    private String rawImagePath;
    private String processedImagePath;
    private String layoutType;
    private Integer rawWidth;
    private Integer rawHeight;
    private Integer processedWidth;
    private Integer processedHeight;
    private BigDecimal avgConfidence;
}
