package com.zhiyue.controller;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.zhiyue.common.ApiResponse;
import com.zhiyue.entity.KnowledgePoint;
import com.zhiyue.entity.Question;
import com.zhiyue.entity.QuestionKp;
import com.zhiyue.entity.VariantQuestion;
import com.zhiyue.mapper.KnowledgePointMapper;
import com.zhiyue.mapper.QuestionKpMapper;
import com.zhiyue.mapper.QuestionMapper;
import com.zhiyue.mapper.VariantQuestionMapper;
import com.zhiyue.service.LearnerProfileService;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

/**
 * 自适应薄弱攻坚微测验：按高杠杆靶点优先组卷，变式题与错题交替。
 */
@RestController
@RequestMapping("/api")
public class QuizController {

    private final LearnerProfileService profileService;
    private final VariantQuestionMapper variantMapper;
    private final QuestionKpMapper questionKpMapper;
    private final QuestionMapper questionMapper;
    private final KnowledgePointMapper kpMapper;

    public QuizController(LearnerProfileService profileService,
                          VariantQuestionMapper variantMapper,
                          QuestionKpMapper questionKpMapper,
                          QuestionMapper questionMapper,
                          KnowledgePointMapper kpMapper) {
        this.profileService = profileService;
        this.variantMapper = variantMapper;
        this.questionKpMapper = questionKpMapper;
        this.questionMapper = questionMapper;
        this.kpMapper = kpMapper;
    }

    @PostMapping("/quiz/adaptive/generate")
    public ApiResponse<Map<String, Object>> generate(@RequestBody(required = false) Map<String, Object> body) {
        String subject = normalizeSubject(body == null ? null : body.get("subject"));
        int count = body != null && body.get("count") instanceof Number number
                ? number.intValue() : 5;
        count = Math.max(1, Math.min(10, count));

        @SuppressWarnings("unchecked")
        List<Map<String, Object>> targets = (List<Map<String, Object>>) profileService
                .overview(subject, false).getOrDefault("leverageTargets", List.of());

        List<Map<String, Object>> items = new ArrayList<>();
        Set<String> focusKps = new LinkedHashSet<>();
        Set<String> used = new HashSet<>();
        for (Map<String, Object> target : targets) {
            if (items.size() >= count) {
                break;
            }
            String kpCode = String.valueOf(target.get("kpCode"));
            String kpName = String.valueOf(target.get("kpName"));
            double leverageScore = target.get("leverageScore") instanceof Number number
                    ? number.doubleValue() : 0.0;
            String reason = "高杠杆薄弱点，补通可解锁 "
                    + (target.get("downstreamCount") instanceof Number number ? number.intValue() : 0)
                    + " 个下游考点";

            List<VariantQuestion> variants = variantMapper.selectList(
                    new LambdaQueryWrapper<VariantQuestion>()
                            .eq(VariantQuestion::getKpCode, kpCode)
                            .orderByAsc(VariantQuestion::getId));
            for (VariantQuestion variant : variants) {
                if (items.size() >= count) {
                    break;
                }
                if (!used.add("variant-" + variant.getId())) {
                    continue;
                }
                Map<String, Object> item = baseItem("variant", kpCode, kpName,
                        variant.getDifficulty() == null ? 1.0 : variant.getDifficulty().doubleValue(),
                        variant.getStem(), variant.getAnswer(), variant.getExplanation(),
                        leverageScore, reason);
                item.put("variantId", variant.getId());
                item.put("questionId", variant.getQuestionId());
                items.add(item);
                focusKps.add(kpCode);
            }

            List<QuestionKp> mappings = questionKpMapper.selectList(
                    new LambdaQueryWrapper<QuestionKp>().eq(QuestionKp::getKpCode, kpCode));
            for (QuestionKp mapping : mappings) {
                if (items.size() >= count) {
                    break;
                }
                Question question = questionMapper.selectById(mapping.getQuestionId());
                if (question == null || !("wrong".equals(question.getMarkType())
                        || "half".equals(question.getMarkType()))) {
                    continue;
                }
                if (!used.add("question-" + question.getId())) {
                    continue;
                }
                KnowledgePoint kp = kpMapper.selectOne(new LambdaQueryWrapper<KnowledgePoint>()
                        .eq(KnowledgePoint::getCode, kpCode));
                Map<String, Object> item = baseItem("question", kpCode,
                        kp != null && kp.getName() != null ? kp.getName() : kpName,
                        question.getDifficulty() == null ? 1.0 : question.getDifficulty().doubleValue(),
                        question.getStem(), null, "原卷未提供标准答案，请人工复核",
                        leverageScore, reason);
                item.put("questionId", question.getId());
                item.put("studentAnswer", question.getAnswerText());
                items.add(item);
                focusKps.add(kpCode);
            }
        }

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("quizId", "QUIZ-" + UUID.randomUUID().toString().substring(0, 8).toUpperCase());
        result.put("subject", subject == null ? "all" : subject);
        result.put("focusKps", new ArrayList<>(focusKps));
        result.put("estimatedMinutes", items.size() * 3);
        result.put("totalCount", items.size());
        result.put("items", items);
        return ApiResponse.ok(result);
    }

    private Map<String, Object> baseItem(String type, String kpCode, String kpName, double difficulty,
                                         String stem, String answer, String explanation,
                                         double leverageScore, String reason) {
        Map<String, Object> item = new LinkedHashMap<>();
        item.put("itemType", type);
        item.put("kpCode", kpCode);
        item.put("kpName", kpName);
        item.put("difficulty", difficulty);
        item.put("stem", stem);
        item.put("referenceAnswer", answer);
        item.put("referenceAnswerAvailable", answer != null && !answer.isBlank());
        item.put("explanation", explanation);
        item.put("leverageScore", leverageScore);
        item.put("leverageReason", reason);
        return item;
    }

    private String normalizeSubject(Object value) {
        if (value == null) {
            return null;
        }
        String subject = String.valueOf(value).trim();
        return subject.isBlank() || "all".equalsIgnoreCase(subject) ? null : subject;
    }
}
