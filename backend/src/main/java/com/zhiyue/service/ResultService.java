package com.zhiyue.service;

import com.zhiyue.common.JsonText;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.zhiyue.common.BizException;
import com.zhiyue.entity.AnalysisResult;
import com.zhiyue.entity.KpChunk;
import com.zhiyue.entity.ParseTask;
import com.zhiyue.entity.Question;
import com.zhiyue.entity.QuestionAnalysis;
import com.zhiyue.entity.QuestionKp;
import com.zhiyue.entity.VariantQuestion;
import com.zhiyue.mapper.AnalysisResultMapper;
import com.zhiyue.mapper.KpChunkMapper;
import com.zhiyue.mapper.ParseTaskMapper;
import com.zhiyue.mapper.QuestionAnalysisMapper;
import com.zhiyue.mapper.QuestionKpMapper;
import com.zhiyue.mapper.QuestionMapper;
import com.zhiyue.mapper.VariantQuestionMapper;
import org.springframework.stereotype.Service;

import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@Service
public class ResultService {

    private final ParseTaskMapper taskMapper;
    private final AnalysisResultMapper analysisMapper;
    private final QuestionAnalysisMapper questionAnalysisMapper;
    private final VariantQuestionMapper variantMapper;
    private final KpChunkMapper chunkMapper;
    private final QuestionMapper questionMapper;
    private final QuestionKpMapper questionKpMapper;

    public ResultService(ParseTaskMapper taskMapper,
                         AnalysisResultMapper analysisMapper,
                         QuestionAnalysisMapper questionAnalysisMapper,
                         VariantQuestionMapper variantMapper,
                         KpChunkMapper chunkMapper,
                         QuestionMapper questionMapper,
                         QuestionKpMapper questionKpMapper) {
        this.taskMapper = taskMapper;
        this.analysisMapper = analysisMapper;
        this.questionAnalysisMapper = questionAnalysisMapper;
        this.variantMapper = variantMapper;
        this.chunkMapper = chunkMapper;
        this.questionMapper = questionMapper;
        this.questionKpMapper = questionKpMapper;
    }

    public Map<String, Object> analysis(Long taskId) {
        ParseTask task = requireTask(taskId);
        AnalysisResult summary = analysisMapper.selectOne(new LambdaQueryWrapper<AnalysisResult>()
                .eq(AnalysisResult::getTaskId, taskId));
        List<QuestionAnalysis> items = questionAnalysisMapper.selectList(
                new LambdaQueryWrapper<QuestionAnalysis>().eq(QuestionAnalysis::getTaskId, taskId));

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("taskId", task.getId());
        result.put("taskNo", task.getTaskNo());
        result.put("status", task.getStatus());
        result.put("summary", summary == null ? null : summary.getSummary());
        result.put("weakPoints", summary == null ? null : summary.getWeakPoints());
        result.put("citationViolationRate", summary == null ? null : summary.getCitationViolationRate());
        result.put("refusalRate", summary == null ? null : summary.getRefusalRate());
        result.put("items", items);
        return result;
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
            markdown.append("### ").append(question.getQid()).append(" ").append(question.getStem()).append("\n\n")
                    .append("- 批改：").append(question.getMarkType())
                    .append("（").append(question.getScore()).append("/").append(question.getFullScore()).append("）\n")
                    .append("- 知识点：").append(kpByQuestion.getOrDefault(question.getId(), "待映射")).append("\n");
            QuestionAnalysis analysis = analysisByQuestion.get(question.getId());
            if (analysis != null) {
                markdown.append("- 归因：").append(analysis.getErrorType()).append("\n")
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
