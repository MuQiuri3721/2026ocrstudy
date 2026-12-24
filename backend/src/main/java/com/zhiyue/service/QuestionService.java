package com.zhiyue.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.baomidou.mybatisplus.core.conditions.update.LambdaUpdateWrapper;
import com.zhiyue.common.BizException;
import com.zhiyue.common.UserContext;
import com.zhiyue.dto.QuestionView;
import com.zhiyue.dto.UpdateQuestionRequest;
import com.zhiyue.entity.Mastery;
import com.zhiyue.entity.MasterySnapshot;
import com.zhiyue.entity.ParseTask;
import com.zhiyue.entity.Question;
import com.zhiyue.entity.QuestionKp;
import com.zhiyue.entity.ReviewItem;
import com.zhiyue.entity.DocPage;
import com.zhiyue.mapper.DocPageMapper;
import com.zhiyue.mapper.MasteryMapper;
import com.zhiyue.mapper.MasterySnapshotMapper;
import com.zhiyue.mapper.ParseTaskMapper;
import com.zhiyue.mapper.QuestionKpMapper;
import com.zhiyue.mapper.QuestionMapper;
import com.zhiyue.mapper.ReviewItemMapper;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.math.RoundingMode;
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
    private final MasteryMapper masteryMapper;
    private final MasterySnapshotMapper masterySnapshotMapper;
    private final DocPageMapper docPageMapper;
    private final ReviewItemMapper reviewItemMapper;

    public QuestionService(ParseTaskMapper taskMapper,
                           QuestionMapper questionMapper,
                           QuestionKpMapper questionKpMapper,
                           MasteryMapper masteryMapper,
                           MasterySnapshotMapper masterySnapshotMapper,
                           DocPageMapper docPageMapper,
                           ReviewItemMapper reviewItemMapper) {
        this.taskMapper = taskMapper;
        this.questionMapper = questionMapper;
        this.questionKpMapper = questionKpMapper;
        this.masteryMapper = masteryMapper;
        this.masterySnapshotMapper = masterySnapshotMapper;
        this.docPageMapper = docPageMapper;
        this.reviewItemMapper = reviewItemMapper;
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
        // 结论回原卷：把题目所在页码与页图尺寸一并返回，前端才能翻到正确页并把题框画准
        Map<Long, DocPage> pageMap = pageMap(questions);
        return questions.stream()
                .map(q -> toView(q, kpMap.getOrDefault(q.getId(), List.of()), pageMap.get(q.getPageId())))
                .toList();
    }

    private Map<Long, DocPage> pageMap(List<Question> questions) {
        List<Long> pageIds = questions.stream().map(Question::getPageId).filter(id -> id != null).distinct().toList();
        if (pageIds.isEmpty()) {
            return Map.of();
        }
        Map<Long, DocPage> result = new HashMap<>();
        for (DocPage page : docPageMapper.selectBatchIds(pageIds)) {
            result.put(page.getId(), page);
        }
        return result;
    }

    private DocPage pageOf(Long pageId) {
        return pageId == null ? null : docPageMapper.selectById(pageId);
    }

    @Transactional(rollbackFor = Exception.class)
    public QuestionView update(Long id, UpdateQuestionRequest request) {
        Question question = questionMapper.selectById(id);
        if (question == null) {
            throw new BizException(404, "题目不存在");
        }
        String previousMark = question.getMarkType();
        BigDecimal previousScore = question.getScore();
        boolean markChanged = request.markType() != null && !request.markType().equals(previousMark);
        boolean scoreChanged = request.score() != null
                && (previousScore == null || previousScore.compareTo(request.score()) != 0);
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
        if (scoreChanged) {
            question.setScore(request.score());
        } else if (markChanged && question.getFullScore() != null) {
            BigDecimal full = question.getFullScore();
            switch (question.getMarkType()) {
                case "correct" -> question.setScore(full);
                case "half" -> question.setScore(full.multiply(new BigDecimal("0.5"))
                        .setScale(1, RoundingMode.HALF_UP));
                case "wrong" -> question.setScore(BigDecimal.ZERO.setScale(1));
                default -> {
                }
            }
        }
        // 未批改题目不保留任何历史得分，避免前端把未批改卷显示成 0 分；也避免误触发掌握度更新
        boolean ungraded = "none".equals(question.getMarkType());
        question.setNeedsReview(0);
        question.setIsReviewed(1);
        question.setReviewedAt(LocalDateTime.now());
        questionMapper.updateById(question);
        if (ungraded) {
            // MyBatis-Plus updateById 默认忽略 null 字段，必须显式置空 score 列
            question.setScore(null);
            questionMapper.update(null, new LambdaUpdateWrapper<Question>()
                    .eq(Question::getId, question.getId())
                    .set(Question::getScore, null));
        }

        if (markChanged && ("correct".equals(question.getMarkType()) || "none".equals(question.getMarkType()))) {
            reviewItemMapper.delete(new LambdaQueryWrapper<ReviewItem>()
                    .eq(ReviewItem::getQuestionId, question.getId()));
        }

        if ((markChanged || scoreChanged) && !"none".equals(question.getMarkType())) {
            recalculateMastery(question);
        }

        List<String> kpCodes = questionKpMapper.selectList(new LambdaQueryWrapper<QuestionKp>()
                        .eq(QuestionKp::getQuestionId, id))
                .stream().map(QuestionKp::getKpCode).toList();
        return toView(question, kpCodes, pageOf(question.getPageId()));
    }

    private void recalculateMastery(Question question) {
        List<String> kpCodes = questionKpMapper.selectList(new LambdaQueryWrapper<QuestionKp>()
                        .eq(QuestionKp::getQuestionId, question.getId()))
                .stream().map(QuestionKp::getKpCode).distinct().toList();
        if (kpCodes.isEmpty()) {
            return;
        }
        double fullScore = question.getFullScore() == null ? 0 : question.getFullScore().doubleValue();
        double score = question.getScore() == null ? 0 : question.getScore().doubleValue();
        double ratio;
        if (fullScore > 0) {
            ratio = Math.max(0, Math.min(1, score / fullScore));
        } else {
            ratio = switch (question.getMarkType() == null ? "" : question.getMarkType()) {
                case "correct" -> 0.9;
                case "half" -> 0.45;
                case "wrong" -> 0.2;
                default -> 0.5;
            };
        }
        double difficulty = question.getDifficulty() == null ? 1.0 : question.getDifficulty().doubleValue();
        double deltaEvidence = difficulty <= 0.9 ? 0.8 : (difficulty <= 1.1 ? 1.0 : 1.2);
        Long userId = question.getUserId() != null ? question.getUserId() : UserContext.getUserId();
        LocalDateTime now = LocalDateTime.now();

        for (String kpCode : kpCodes) {
            Mastery existing = masteryMapper.selectOne(new LambdaQueryWrapper<Mastery>()
                    .eq(Mastery::getKpCode, kpCode));
            BigDecimal before = existing == null ? null : existing.getScore();
            double after;
            if (before == null) {
                after = (ratio * deltaEvidence + 1.0 * 0.5) / (deltaEvidence + 1.0);
            } else {
                after = 0.3 * ratio + 0.7 * before.doubleValue();
            }
            after = Math.max(0, Math.min(1, after));
            double evidenceBefore = existing == null || existing.getEvidence() == null
                    ? 0 : existing.getEvidence().doubleValue();
            double evidenceAfter = evidenceBefore + deltaEvidence;

            BigDecimal scoreValue = BigDecimal.valueOf(after).setScale(3, RoundingMode.HALF_UP);
            BigDecimal evidenceValue = BigDecimal.valueOf(evidenceAfter).setScale(2, RoundingMode.HALF_UP);
            String evidenceStatus = evidenceAfter >= 2.0 ? "sufficient" : "insufficient";
            if (existing == null) {
                Mastery mastery = new Mastery();
                mastery.setUserId(userId);
                mastery.setKpCode(kpCode);
                mastery.setScore(scoreValue);
                mastery.setEvidence(evidenceValue);
                mastery.setEvidenceStatus(evidenceStatus);
                mastery.setUpdatedAt(now);
                try {
                    masteryMapper.insert(mastery);
                } catch (DataIntegrityViolationException ex) {
                    Mastery current = masteryMapper.selectOne(new LambdaQueryWrapper<Mastery>()
                            .eq(Mastery::getKpCode, kpCode));
                    if (current == null) {
                        throw ex;
                    }
                    before = current.getScore();
                    double curBefore = before == null ? 0.5 : before.doubleValue();
                    double curAfter = Math.max(0, Math.min(1, 0.3 * ratio + 0.7 * curBefore));
                    double curEvBefore = current.getEvidence() == null ? 0 : current.getEvidence().doubleValue();
                    double curEvAfter = curEvBefore + deltaEvidence;
                    scoreValue = BigDecimal.valueOf(curAfter).setScale(3, RoundingMode.HALF_UP);
                    evidenceValue = BigDecimal.valueOf(curEvAfter).setScale(2, RoundingMode.HALF_UP);
                    evidenceStatus = curEvAfter >= 2.0 ? "sufficient" : "insufficient";
                    current.setScore(scoreValue);
                    current.setEvidence(evidenceValue);
                    current.setEvidenceStatus(evidenceStatus);
                    current.setUpdatedAt(now);
                    masteryMapper.updateById(current);
                }
            } else {
                existing.setScore(scoreValue);
                existing.setEvidence(evidenceValue);
                existing.setEvidenceStatus(evidenceStatus);
                existing.setUpdatedAt(now);
                masteryMapper.updateById(existing);
            }

            MasterySnapshot snapshot = new MasterySnapshot();
            snapshot.setUserId(userId);
            snapshot.setTaskId(question.getTaskId());
            snapshot.setKpCode(kpCode);
            snapshot.setExamScore(BigDecimal.valueOf(ratio).setScale(3, RoundingMode.HALF_UP));
            snapshot.setMasteryBefore(before);
            snapshot.setMasteryAfter(scoreValue);
            snapshot.setCreatedAt(now);
            masterySnapshotMapper.insert(snapshot);
        }
    }

    private void requireTask(Long taskId) {
        ParseTask task = taskMapper.selectById(taskId);
        if (task == null) {
            throw new BizException(404, "任务不存在");
        }
    }

    private QuestionView toView(Question question, List<String> kpCodes, DocPage page) {
        boolean processed = "processed".equalsIgnoreCase(question.getBboxCoord());
        Integer pageWidth = page == null ? null : (processed ? page.getProcessedWidth() : page.getRawWidth());
        Integer pageHeight = page == null ? null : (processed ? page.getProcessedHeight() : page.getRawHeight());
        return new QuestionView(question.getId(), question.getTaskId(), question.getQid(), question.getBbox(),
                question.getBboxCoord(), page == null ? null : page.getPageNo(), pageWidth, pageHeight,
                question.getStem(), question.getOriginalStem(),
                question.getAnswerText(), question.getOriginalAnswer(), question.getMarkType(),
                question.getScore(), question.getFullScore(), question.getDifficulty(),
                question.getOcrConfidence(), question.getNeedsReview(), question.getIsReviewed(),
                question.getSource(), kpCodes,
                question.getVlmCandidateStem(), question.getVlmCandidateAnswer(),
                question.getReviewReason(), question.getVlmEditRatio());
    }
}
