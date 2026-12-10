package com.zhiyue.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.zhiyue.entity.KnowledgePoint;
import com.zhiyue.entity.KpChunk;
import com.zhiyue.entity.KpDependency;
import com.zhiyue.entity.ParseTask;
import com.zhiyue.entity.Question;
import com.zhiyue.entity.QuestionAnalysis;
import com.zhiyue.entity.QuestionKp;
import com.zhiyue.entity.SubjectConfig;
import com.zhiyue.entity.VariantQuestion;
import com.zhiyue.mapper.KnowledgePointMapper;
import com.zhiyue.mapper.KpChunkMapper;
import com.zhiyue.mapper.KpDependencyMapper;
import com.zhiyue.mapper.ParseTaskMapper;
import com.zhiyue.mapper.QuestionAnalysisMapper;
import com.zhiyue.mapper.QuestionKpMapper;
import com.zhiyue.mapper.QuestionMapper;
import com.zhiyue.mapper.SubjectConfigMapper;
import com.zhiyue.mapper.VariantQuestionMapper;
import org.springframework.stereotype.Service;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * 纸质复习卷 / Anki 导出共用的只读查询上下文。
 * 所有带 user_id 的表均由 MyBatis-Plus 租户拦截器自动隔离。
 */
@Service
public class StudyExportQueryService {

    private static final Map<String, String> DEFAULT_SUBJECT_NAMES = Map.of(
            "math_high", "高中数学",
            "math_junior", "初中数学",
            "physics_high", "高中物理",
            "chemistry_high", "高中化学",
            "english_high", "高中英语",
            "chinese_high", "高中语文",
            "cs_408", "计算机专业基础 408"
    );

    private final ParseTaskMapper taskMapper;
    private final QuestionMapper questionMapper;
    private final QuestionKpMapper questionKpMapper;
    private final QuestionAnalysisMapper analysisMapper;
    private final VariantQuestionMapper variantMapper;
    private final KnowledgePointMapper kpMapper;
    private final KpDependencyMapper dependencyMapper;
    private final KpChunkMapper chunkMapper;
    private final SubjectConfigMapper subjectConfigMapper;

    public StudyExportQueryService(ParseTaskMapper taskMapper,
                                   QuestionMapper questionMapper,
                                   QuestionKpMapper questionKpMapper,
                                   QuestionAnalysisMapper analysisMapper,
                                   VariantQuestionMapper variantMapper,
                                   KnowledgePointMapper kpMapper,
                                   KpDependencyMapper dependencyMapper,
                                   KpChunkMapper chunkMapper,
                                   SubjectConfigMapper subjectConfigMapper) {
        this.taskMapper = taskMapper;
        this.questionMapper = questionMapper;
        this.questionKpMapper = questionKpMapper;
        this.analysisMapper = analysisMapper;
        this.variantMapper = variantMapper;
        this.kpMapper = kpMapper;
        this.dependencyMapper = dependencyMapper;
        this.chunkMapper = chunkMapper;
        this.subjectConfigMapper = subjectConfigMapper;
    }

    public record Context(
            String requestedSubject,
            List<ParseTask> tasks,
            List<Question> questions,
            Map<Long, List<QuestionKp>> kpByQuestion,
            Map<Long, QuestionAnalysis> analysisByQuestion,
            Map<Long, List<VariantQuestion>> variantsByQuestion,
            Map<String, KnowledgePoint> kpByCode,
            Map<String, List<String>> prerequisitesByKp,
            Map<String, List<KpChunk>> chunksByKp,
            Map<String, String> subjectNames,
            Map<Long, ParseTask> taskById
    ) {
        public boolean isEmpty() {
            return questions.isEmpty();
        }

        public String effectiveSubject() {
            if (requestedSubject != null) {
                return requestedSubject;
            }
            if (tasks.size() == 1) {
                String subject = tasks.get(0).getSubject();
                return subject == null || subject.isBlank() ? "all" : subject;
            }
            return "all";
        }

        public String subjectName(String code) {
            if (code == null || code.isBlank() || "all".equalsIgnoreCase(code)) {
                return "全学科";
            }
            return subjectNames.getOrDefault(code, code);
        }

        public String kpName(String code) {
            if (code == null || code.isBlank() || "GENERAL".equals(code)) {
                return "综合考点";
            }
            KnowledgePoint point = kpByCode.get(code);
            return point == null || point.getName() == null || point.getName().isBlank()
                    ? code : point.getName();
        }

        public String kpChapter(String code) {
            KnowledgePoint point = kpByCode.get(code);
            return point == null || point.getChapter() == null || point.getChapter().isBlank()
                    ? "综合专题" : point.getChapter();
        }
    }

    public Context load(String subject, Long taskId) {
        String normalized = normalizeSubject(subject);
        List<ParseTask> tasks;
        if (taskId != null) {
            ParseTask task = taskMapper.selectById(taskId);
            if (task == null || (normalized != null && !normalized.equals(task.getSubject()))) {
                tasks = List.of();
            } else {
                tasks = List.of(task);
            }
        } else {
            tasks = taskMapper.selectList(new LambdaQueryWrapper<ParseTask>()
                    .eq(normalized != null, ParseTask::getSubject, normalized)
                    .orderByDesc(ParseTask::getCreatedAt));
        }

        Map<Long, ParseTask> taskById = new LinkedHashMap<>();
        for (ParseTask task : tasks) {
            taskById.put(task.getId(), task);
        }
        List<Long> taskIds = new ArrayList<>(taskById.keySet());

        List<Question> questions = taskIds.isEmpty() ? List.of()
                : questionMapper.selectList(new LambdaQueryWrapper<Question>()
                .in(Question::getTaskId, taskIds)
                .in(Question::getMarkType, List.of("wrong", "half"))
                .orderByAsc(Question::getId));

        Map<Long, List<QuestionKp>> kpByQuestion = new LinkedHashMap<>();
        Set<String> kpCodes = new LinkedHashSet<>();
        if (!questions.isEmpty()) {
            List<Long> questionIds = questions.stream().map(Question::getId).toList();
            List<QuestionKp> mappings = questionKpMapper.selectList(new LambdaQueryWrapper<QuestionKp>()
                    .in(QuestionKp::getQuestionId, questionIds)
                    .orderByDesc(QuestionKp::getConfidence));
            for (QuestionKp mapping : mappings) {
                kpByQuestion.computeIfAbsent(mapping.getQuestionId(), key -> new ArrayList<>()).add(mapping);
                if (mapping.getKpCode() != null && !mapping.getKpCode().isBlank()) {
                    kpCodes.add(mapping.getKpCode());
                }
            }
        }

        Map<Long, QuestionAnalysis> analysisByQuestion = new LinkedHashMap<>();
        Map<Long, List<VariantQuestion>> variantsByQuestion = new LinkedHashMap<>();
        if (!taskIds.isEmpty()) {
            for (QuestionAnalysis analysis : analysisMapper.selectList(new LambdaQueryWrapper<QuestionAnalysis>()
                    .in(QuestionAnalysis::getTaskId, taskIds)
                    .orderByAsc(QuestionAnalysis::getId))) {
                analysisByQuestion.putIfAbsent(analysis.getQuestionId(), analysis);
            }
            for (VariantQuestion variant : variantMapper.selectList(new LambdaQueryWrapper<VariantQuestion>()
                    .in(VariantQuestion::getTaskId, taskIds)
                    .orderByAsc(VariantQuestion::getId))) {
                variantsByQuestion.computeIfAbsent(variant.getQuestionId(), key -> new ArrayList<>()).add(variant);
                if (variant.getKpCode() != null && !variant.getKpCode().isBlank()) {
                    kpCodes.add(variant.getKpCode());
                }
            }
        }

        Map<String, KnowledgePoint> kpByCode = new HashMap<>();
        for (KnowledgePoint point : kpMapper.selectList(null)) {
            if (point.getCode() != null) {
                kpByCode.put(point.getCode(), point);
            }
        }

        Map<String, List<String>> prerequisitesByKp = new HashMap<>();
        for (KpDependency dependency : dependencyMapper.selectList(null)) {
            if (dependency.getTopicId() != null && dependency.getPrerequisiteId() != null) {
                prerequisitesByKp.computeIfAbsent(dependency.getTopicId(), key -> new ArrayList<>())
                        .add(dependency.getPrerequisiteId());
            }
        }

        Map<String, List<KpChunk>> chunksByKp = new LinkedHashMap<>();
        if (!kpCodes.isEmpty()) {
            for (KpChunk chunk : chunkMapper.selectList(new LambdaQueryWrapper<KpChunk>()
                    .in(KpChunk::getKpCode, kpCodes)
                    .orderByAsc(KpChunk::getId))) {
                chunksByKp.computeIfAbsent(chunk.getKpCode(), key -> new ArrayList<>()).add(chunk);
            }
        }

        Map<String, String> subjectNames = new HashMap<>(DEFAULT_SUBJECT_NAMES);
        for (SubjectConfig config : subjectConfigMapper.selectList(null)) {
            if (config.getSubjectCode() != null && config.getSubjectName() != null) {
                subjectNames.put(config.getSubjectCode(), config.getSubjectName());
            }
        }

        return new Context(normalized, List.copyOf(tasks), List.copyOf(questions),
                kpByQuestion, analysisByQuestion, variantsByQuestion, kpByCode,
                prerequisitesByKp, chunksByKp, subjectNames, taskById);
    }

    private static String normalizeSubject(String subject) {
        if (subject == null || subject.isBlank() || "all".equalsIgnoreCase(subject)) {
            return null;
        }
        return subject.trim();
    }
}
