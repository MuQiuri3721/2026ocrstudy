package com.zhiyue.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableLogic;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.math.BigDecimal;
import java.time.LocalDateTime;

@Data
@TableName("subject_config")
public class SubjectConfig {

    @TableId(type = IdType.AUTO)
    private Long id;
    private String subjectCode;
    private String subjectName;
    private String stage;
    private String category;
    private Integer kpCount;
    private Integer chunkCount;
    private Integer edgeCount;
    private Integer hasMathFormula;
    private String description;
    private String sourceLicense;
    private String indexPath;
    private String promptVersion;
    private String questionRegex;
    private Integer enabled;
    private LocalDateTime createdAt;
}
