package com.zhiyue.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.zhiyue.common.BizException;
import com.zhiyue.dto.QuestionView;
import com.zhiyue.dto.UpdateQuestionRequest;
import com.zhiyue.entity.ParseTask;
import com.zhiyue.entity.Question;
import com.zhiyue.entity.QuestionKp;
import com.zhiyue.mapper.ParseTaskMapper;
import com.zhiyue.mapper.QuestionKpMapper;
import com.zhiyue.mapper.QuestionMapper;
import org.springframework.stereotype.Service;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

@Service
public class QuestionService {

    private final ParseTaskMapper taskMapper;
    private final QuestionMapper questionMapper;
    private final QuestionKpMapper questionKpMapper;

    public QuestionService(ParseTaskMapper taskMapper,
                           QuestionMapper questionMapper,
                           QuestionKpMapper questionKpMapper) {
        this.taskMapper = taskMapper;
        this.questionMapper = questionMapper;
        this.questionKpMapper = questionKpMapper;
    }

    public List<QuestionView> listByTask(Long taskId) {
        requireTask(taskId);
        List<Question> questions = questionMapper.selectList(new LambdaQueryWrapper<Question>()
                .eq(Question::getTaskId, taskId)
                .orderByAsc(Question::getId));
        if (questions.isEmpty()) {
            return List.of();
        }

        List<Long> ids = questions.stream().map(Question::getId).toList();
        List<QuestionKp> mappings = questionKpMapper.selectList(new LambdaQueryWrapper<QuestionKp>()
                .in(QuestionKp::getQuestionId, ids));
        Map<Long, List<String>> kpMap = new HashMap<>();
        for (QuestionKp mapping : mappings) {
            kpMap.computeIfAbsent(mapping.getQuestionId(), key -> new ArrayList<>()).add(mapping.getKpCode());
        }
        return questions.stream().map(q -> toView(q, kpMap.getOrDefault(q.getId(), List.of()))).toList();
    }

    public QuestionView update(Long id, UpdateQuestionRequest request) {
        Question question = questionMapper.selectById(id);
        if (question == null) {
            throw new BizException(404, "题目不存在");
        }
        // 首次校对时保留原始 OCR 文本，后续编辑不再覆盖
        if (question.getOriginalStem() == null) {
            question.setOriginalStem(question.getStem());
        }
        if (question.getOriginalAnswer() == null) {
            question.setOriginalAnswer(question.getAnswerText());
        }
        if (request.stem() != null) {
            question.setStem(request.stem());
        }
        if (request.answerText() != null) {
            question.setAnswerText(request.answerText());
        }
        if (request.markType() != null) {
            question.setMarkType(request.markType());
        }
        if (request.score() != null) {
            question.setScore(request.score());
        }
        question.setNeedsReview(0);
        question.setIsReviewed(1);
        question.setReviewedAt(LocalDateTime.now());
        questionMapper.updateById(question);

        List<String> kpCodes = questionKpMapper.selectList(new LambdaQueryWrapper<QuestionKp>()
                        .eq(QuestionKp::getQuestionId, id))
                .stream().map(QuestionKp::getKpCode).toList();
        return toView(question, kpCodes);
    }

    private void requireTask(Long taskId) {
        ParseTask task = taskMapper.selectById(taskId);
        if (task == null) {
            throw new BizException(404, "任务不存在");
        }
    }

    private QuestionView toView(Question question, List<String> kpCodes) {
        return new QuestionView(question.getId(), question.getQid(), question.getBbox(),
                question.getBboxCoord(), question.getStem(), question.getOriginalStem(),
                question.getAnswerText(), question.getOriginalAnswer(), question.getMarkType(),
                question.getScore(), question.getFullScore(), question.getDifficulty(),
                question.getOcrConfidence(), question.getNeedsReview(), question.getIsReviewed(),
                question.getSource(), kpCodes);
    }
}
