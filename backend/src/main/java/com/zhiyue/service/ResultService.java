package com.zhiyue.service;

import com.zhiyue.common.JsonText;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.zhiyue.common.BizException;
import com.zhiyue.entity.AnalysisResult;
import com.zhiyue.entity.KnowledgePoint;
import com.zhiyue.entity.KpChunk;
import com.zhiyue.entity.Mastery;
import com.zhiyue.entity.ParseTask;
import com.zhiyue.entity.Question;
import com.zhiyue.entity.QuestionAnalysis;
import com.zhiyue.entity.QuestionKp;
import com.zhiyue.entity.VariantQuestion;
import com.zhiyue.mapper.AnalysisResultMapper;
import com.zhiyue.mapper.KnowledgePointMapper;
import com.zhiyue.mapper.KpChunkMapper;
import com.zhiyue.mapper.MasteryMapper;
import com.zhiyue.mapper.ParseTaskMapper;
import com.zhiyue.mapper.QuestionAnalysisMapper;
import com.zhiyue.mapper.QuestionKpMapper;
import com.zhiyue.mapper.QuestionMapper;
import com.zhiyue.mapper.VariantQuestionMapper;
import org.springframework.stereotype.Service;

import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

@Service
public class ResultService {

    private final ParseTaskMapper taskMapper;
    private final AnalysisResultMapper analysisMapper;
    private final QuestionAnalysisMapper questionAnalysisMapper;
    private final VariantQuestionMapper variantMapper;
    private final KpChunkMapper chunkMapper;
    private final QuestionMapper questionMapper;
    private final QuestionKpMapper questionKpMapper;
    private final KnowledgePointMapper knowledgePointMapper;
    private final MasteryMapper masteryMapper;
    private static final ObjectMapper JSON = new ObjectMapper();

    public ResultService(ParseTaskMapper taskMapper,
                         AnalysisResultMapper analysisMapper,
                         QuestionAnalysisMapper questionAnalysisMapper,
                         VariantQuestionMapper variantMapper,
                         KpChunkMapper chunkMapper,
                         QuestionMapper questionMapper,
                         QuestionKpMapper questionKpMapper,
                         KnowledgePointMapper knowledgePointMapper,
                         MasteryMapper masteryMapper) {
        this.taskMapper = taskMapper;
        this.analysisMapper = analysisMapper;
        this.questionAnalysisMapper = questionAnalysisMapper;
        this.variantMapper = variantMapper;
        this.chunkMapper = chunkMapper;
        this.questionMapper = questionMapper;
        this.questionKpMapper = questionKpMapper;
        this.knowledgePointMapper = knowledgePointMapper;
        this.masteryMapper = masteryMapper;
    }

    public Map<String, Object> analysis(Long taskId) {
        ParseTask task = requireTask(taskId);
        AnalysisResult summary = analysisMapper.selectOne(new LambdaQueryWrapper<AnalysisResult>()
                .eq(AnalysisResult::getTaskId, taskId));
        List<QuestionAnalysis> items = questionAnalysisMapper.selectList(
                new LambdaQueryWrapper<QuestionAnalysis>().eq(QuestionAnalysis::getTaskId, taskId));
        // 旧模型/历史数据会给正确、未批改的题也写错因：读接口时统一收敛，
        // 否则前端会把这些题显示成「方法缺失」（导出和统计侧已各自过滤）
        Map<Long, String> markByQuestion = questionMapper.selectList(new LambdaQueryWrapper<Question>()
                        .eq(Question::getTaskId, taskId)).stream()
                .collect(Collectors.toMap(Question::getId,
                        q -> q.getMarkType() == null ? "none" : q.getMarkType(), (a, b) -> a));
        for (QuestionAnalysis item : items) {
            String mark = markByQuestion.getOrDefault(item.getQuestionId(), "none");
            if (!"wrong".equals(mark) && !"half".equals(mark)) {
                item.setErrorType(null);
            }
        }

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("taskId", task.getId());
        result.put("taskNo", task.getTaskNo());
        result.put("status", task.getStatus());
        result.put("summary", summary == null ? null : summary.getSummary());
        result.put("model", summary == null ? null : summary.getModel());
        result.put("promptVer", summary == null ? null : summary.getPromptVer());
        result.put("vlmTriggerRate", summary == null ? null : summary.getVlmTriggerRate());
        // 库里存的是 kpCode 数组，直接回传前端只能显示「核心知识点（KP）」，这里补齐名称/章节/掌握度
        result.put("weakPoints", summary == null ? List.of() : buildWeakPoints(task, summary.getWeakPoints()));
        result.put("citationViolationRate", summary == null ? null : summary.getCitationViolationRate());
        result.put("refusalRate", summary == null ? null : summary.getRefusalRate());
        result.put("items", items);
        return result;
    }

    /** 把 weak_points 里的 kpCode 补成报告可直接渲染的薄弱点行。 */
    private List<Map<String, Object>> buildWeakPoints(ParseTask task, String rawJson) {
        List<String> codes = parseKpCodes(rawJson);
        if (codes.isEmpty()) {
            return List.of();
        }
        Map<String, KnowledgePoint> pointMap = knowledgePointMapper.selectList(
                        new LambdaQueryWrapper<KnowledgePoint>().in(KnowledgePoint::getCode, codes))
                .stream().collect(Collectors.toMap(KnowledgePoint::getCode, p -> p, (a, b) -> a));
        Map<String, Double> masteryMap = masteryMapper.selectList(new LambdaQueryWrapper<Mastery>()
                        .eq(Mastery::getUserId, task.getUserId())
                        .in(Mastery::getKpCode, codes))
                .stream().collect(Collectors.toMap(Mastery::getKpCode,
                        m -> m.getScore() == null ? 0.5 : m.getScore().doubleValue(), (a, b) -> a));
        Map<String, Integer> wrongMap = wrongCountByKp(task.getId());

        List<Map<String, Object>> rows = new ArrayList<>();
        for (String code : codes) {
            KnowledgePoint point = pointMap.get(code);
            double mastery = masteryMap.getOrDefault(code, 0.5);
            double weight = point == null || point.getExamWeight() == null
                    ? 1.0 : point.getExamWeight().doubleValue();
            Map<String, Object> row = new LinkedHashMap<>();
            row.put("kpCode", code);
            row.put("kpName", point == null ? code : point.getName());
            row.put("chapter", point == null || point.getChapter() == null ? "未分类" : point.getChapter());
            row.put("mastery", round3(mastery));
            row.put("examWeight", round3(weight));
            row.put("priorityScore", round3(weight * (1 - mastery)));
            row.put("wrongCount", wrongMap.getOrDefault(code, 0));
            rows.add(row);
        }
        rows.sort((a, b) -> Double.compare((double) b.get("priorityScore"), (double) a.get("priorityScore")));
        return rows;
    }

    private Map<String, Integer> wrongCountByKp(Long taskId) {
        List<Question> wrongQuestions = questionMapper.selectList(new LambdaQueryWrapper<Question>()
                .eq(Question::getTaskId, taskId)
                .in(Question::getMarkType, "wrong", "half"));
        if (wrongQuestions.isEmpty()) {
            return Map.of();
        }
        List<Long> ids = wrongQuestions.stream().map(Question::getId).toList();
        Map<String, Integer> counts = new HashMap<>();
        for (QuestionKp link : questionKpMapper.selectList(new LambdaQueryWrapper<QuestionKp>()
                .in(QuestionKp::getQuestionId, ids))) {
            counts.merge(link.getKpCode(), 1, Integer::sum);
        }
        return counts;
    }

    private List<String> parseKpCodes(String rawJson) {
        if (rawJson == null || rawJson.isBlank()) {
            return List.of();
        }
        try {
            JsonNode node = JSON.readTree(rawJson);
            if (!node.isArray()) {
                return List.of();
            }
            List<String> codes = new ArrayList<>();
            for (JsonNode item : node) {
                if (item.isTextual()) {
                    codes.add(item.asText());
                } else if (item.hasNonNull("kpCode")) {
                    codes.add(item.get("kpCode").asText());
                } else if (item.hasNonNull("code")) {
                    codes.add(item.get("code").asText());
                }
            }
            return codes;
        } catch (Exception ex) {
            return List.of();
        }
    }

    private static double round3(double value) {
        return Math.round(value * 1000d) / 1000d;
    }

    public List<VariantQuestion> variants(Long taskId) {
        requireTask(taskId);
        return variantMapper.selectList(new LambdaQueryWrapper<VariantQuestion>()
                .eq(VariantQuestion::getTaskId, taskId)
                .orderByAsc(VariantQuestion::getQuestionId, VariantQuestion::getId));
    }

    public KpChunk chunk(String chunkCode) {
        KpChunk chunk = chunkMapper.selectOne(new LambdaQueryWrapper<KpChunk>()
                .eq(KpChunk::getChunkCode, chunkCode));
        if (chunk == null) {
            throw new BizException(404, "知识卡片不存在");
        }
        return chunk;
    }

    public String exportMarkdown(Long taskId) {
        ParseTask task = requireTask(taskId);
        List<Question> questions = questionMapper.selectList(new LambdaQueryWrapper<Question>()
                .eq(Question::getTaskId, taskId).orderByAsc(Question::getId));
        List<QuestionAnalysis> analyses = questionAnalysisMapper.selectList(
                new LambdaQueryWrapper<QuestionAnalysis>().eq(QuestionAnalysis::getTaskId, taskId));
        List<VariantQuestion> variants = variantMapper.selectList(new LambdaQueryWrapper<VariantQuestion>()
                .eq(VariantQuestion::getTaskId, taskId).orderByAsc(VariantQuestion::getQuestionId));
        List<QuestionKp> mappings = questions.isEmpty() ? List.of()
                : questionKpMapper.selectList(new LambdaQueryWrapper<QuestionKp>()
                .in(QuestionKp::getQuestionId, questions.stream().map(Question::getId).toList()));

        Map<Long, String> kpByQuestion = new HashMap<>();
        mappings.forEach(mapping -> kpByQuestion
                .merge(mapping.getQuestionId(), mapping.getKpCode(), (a, b) -> a + ", " + b));
        Map<Long, QuestionAnalysis> analysisByQuestion = new HashMap<>();
        analyses.forEach(item -> analysisByQuestion.put(item.getQuestionId(), item));

        StringBuilder markdown = new StringBuilder();
        markdown.append("# 知阅启思 · 研学报告\n\n")
                .append("- 任务编号：").append(task.getTaskNo()).append("\n")
                .append("- 学科：").append(task.getSubject()).append("\n")
                .append("- 生成时间：").append(LocalDateTime.now()
                        .format(DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm"))).append("\n\n")
                .append("## 一、题目与批改\n\n");

        for (Question question : questions) {
            String markLabel = switch (question.getMarkType() == null ? "none" : question.getMarkType()) {
                case "correct" -> "正确";
                case "wrong" -> "错误";
                case "half" -> "部分正确";
                default -> "未批改";
            };
            String scoreLabel = question.getScore() == null ? "未评分"
                    : question.getScore().stripTrailingZeros().toPlainString() + "/"
                    + (question.getFullScore() == null ? "未记录" : question.getFullScore().stripTrailingZeros().toPlainString());
            markdown.append("### ").append(question.getQid()).append(" ").append(question.getStem()).append("\n\n")
                    .append("- 批改：").append(markLabel)
                    .append("（").append(scoreLabel).append("）\n")
                    .append("- 知识点：").append(kpByQuestion.getOrDefault(question.getId(), "待映射")).append("\n");
            QuestionAnalysis analysis = analysisByQuestion.get(question.getId());
            // 归因/引用/先修根因只属于错题：正确或未批改的题没有错因可归，打出来就是自相矛盾
            boolean needsAttribution = "wrong".equals(question.getMarkType())
                    || "half".equals(question.getMarkType());
            if (analysis != null && needsAttribution) {
                String errorType = analysis.getErrorType();
                markdown.append("- 归因：")
                        .append(errorType == null || errorType.isBlank() ? "待确认" : errorType).append("\n")
                        .append("- 引用：").append(JsonText.citations(analysis.getCitationsJson())).append("\n")
                        .append("- 先修根因：").append(JsonText.rootCause(analysis.getRootCauseChain())).append("\n");
            }
            markdown.append("\n");
        }

        markdown.append("## 二、变式练习\n\n");
        int index = 1;
        for (VariantQuestion variant : variants) {
            markdown.append("### 变式 ").append(index++).append("\n\n")
                    .append(variant.getStem()).append("\n\n")
                    .append("- 答案：").append(variant.getAnswer()).append("\n")
                    .append("- 解析：").append(variant.getExplanation()).append("\n\n");
        }

        markdown.append("## 三、关联知识卡片\n\n");
        List<String> kpCodes = mappings.stream().map(QuestionKp::getKpCode).distinct().toList();
        if (!kpCodes.isEmpty()) {
            List<KpChunk> chunks = chunkMapper.selectList(new LambdaQueryWrapper<KpChunk>()
                    .in(KpChunk::getKpCode, kpCodes));
            for (KpChunk chunk : chunks) {
                markdown.append("- **[").append(chunk.getChunkCode()).append("]** ")
                        .append(chunk.getContent()).append("\n");
            }
        }
        return markdown.toString();
    }

    private ParseTask requireTask(Long taskId) {
        ParseTask task = taskMapper.selectById(taskId);
        if (task == null) {
            throw new BizException(404, "任务不存在");
        }
        return task;
    }
}
