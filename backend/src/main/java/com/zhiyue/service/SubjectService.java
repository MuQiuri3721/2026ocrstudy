package com.zhiyue.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.zhiyue.common.BizException;
import com.zhiyue.dto.SubjectView;
import com.zhiyue.entity.SubjectConfig;
import com.zhiyue.mapper.SubjectConfigMapper;
import org.springframework.stereotype.Service;

import java.util.List;

@Service
public class SubjectService {

    private final SubjectConfigMapper subjectConfigMapper;

    public SubjectService(SubjectConfigMapper subjectConfigMapper) {
        this.subjectConfigMapper = subjectConfigMapper;
    }

    public List<SubjectView> list(String stage) {
        LambdaQueryWrapper<SubjectConfig> wrapper = new LambdaQueryWrapper<SubjectConfig>()
                .eq(SubjectConfig::getEnabled, 1)
                .orderByAsc(SubjectConfig::getId);
        if (stage != null && !stage.isBlank()) {
            wrapper.eq(SubjectConfig::getStage, stage);
        }
        return subjectConfigMapper.selectList(wrapper).stream().map(this::toView).toList();
    }

    public boolean isEnabled(String code) {
        if (code == null || code.isBlank()) {
            return false;
        }
        Long count = subjectConfigMapper.selectCount(new LambdaQueryWrapper<SubjectConfig>()
                .eq(SubjectConfig::getSubjectCode, code)
                .eq(SubjectConfig::getEnabled, 1));
        return count != null && count > 0;
    }

    public void requireEnabled(String code) {
        if (!isEnabled(code)) {
            throw new BizException("学科未启用: " + code);
        }
    }

    private SubjectView toView(SubjectConfig config) {
        return new SubjectView(
                config.getSubjectCode(),
                config.getSubjectName(),
                config.getStage(),
                config.getCategory(),
                config.getKpCount(),
                config.getChunkCount(),
                config.getEdgeCount(),
                config.getHasMathFormula() != null && config.getHasMathFormula() == 1,
                config.getDescription(),
                config.getSourceLicense(),
                config.getEnabled() != null && config.getEnabled() == 1
        );
    }
}
