package com.zhiyue.controller;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.zhiyue.common.ApiResponse;
import com.zhiyue.common.BizException;
import com.zhiyue.common.UserContext;
import com.zhiyue.entity.KnowledgePoint;
import com.zhiyue.entity.KpChunk;
import com.zhiyue.entity.KpDependency;
import com.zhiyue.entity.Mastery;
import com.zhiyue.entity.MasterySnapshot;
import com.zhiyue.entity.ParseTask;
import com.zhiyue.entity.Question;
import com.zhiyue.entity.QuestionAnalysis;
import com.zhiyue.entity.QuestionKp;
import com.zhiyue.entity.SocraticMessage;
import com.zhiyue.entity.VariantQuestion;
import com.zhiyue.mapper.KnowledgePointMapper;
import com.zhiyue.mapper.KpChunkMapper;
import com.zhiyue.mapper.KpDependencyMapper;
import com.zhiyue.mapper.MasteryMapper;
import com.zhiyue.mapper.MasterySnapshotMapper;
import com.zhiyue.mapper.ParseTaskMapper;
import com.zhiyue.mapper.QuestionAnalysisMapper;
import com.zhiyue.mapper.QuestionKpMapper;
import com.zhiyue.mapper.QuestionMapper;
import com.zhiyue.mapper.SocraticMessageMapper;
import com.zhiyue.mapper.VariantQuestionMapper;
import com.zhiyue.service.AiClient;
import com.zhiyue.service.FsrsService;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * 交互式 AI 研学闭环接口：
 * 1) POST /api/questions/{id}/socratic  — 苏格拉底三阶启发引导（不剧透答案，支持真百炼 qwen-plus + 确定性降级）
 * 2) POST /api/variants/{id}/practice   — 变式题微测验自评提交，实时回流更新掌握度与趋势快照
 */
@RestController
@RequestMapping("/api")
public class InteractiveStudyController {

    private final QuestionMapper questionMapper;
    private final ParseTaskMapper taskMapper;
    private final QuestionKpMapper questionKpMapper;
    private final QuestionAnalysisMapper analysisMapper;
    private final VariantQuestionMapper variantMapper;
    private final KnowledgePointMapper kpMapper;
    private final KpDependencyMapper depMapper;
    private final KpChunkMapper chunkMapper;
    private final MasteryMapper masteryMapper;
    private final MasterySnapshotMapper snapshotMapper;
    private final SocraticMessageMapper socraticMessageMapper;
    private final AiClient aiClient;
    private final FsrsService fsrsService;
    private final ObjectMapper objectMapper;

    public InteractiveStudyController(QuestionMapper questionMapper,
                                      ParseTaskMapper taskMapper,
                                      QuestionKpMapper questionKpMapper,
                                      QuestionAnalysisMapper analysisMapper,
                                      VariantQuestionMapper variantMapper,
                                      KnowledgePointMapper kpMapper,
                                      KpDependencyMapper depMapper,
                                      KpChunkMapper chunkMapper,
                                      MasteryMapper masteryMapper,
                                      MasterySnapshotMapper snapshotMapper,
                                      SocraticMessageMapper socraticMessageMapper,
                                      AiClient aiClient,
                                      FsrsService fsrsService,
                                      ObjectMapper objectMapper) {
        this.questionMapper = questionMapper;
        this.taskMapper = taskMapper;
        this.questionKpMapper = questionKpMapper;
        this.analysisMapper = analysisMapper;
        this.variantMapper = variantMapper;
        this.kpMapper = kpMapper;
        this.depMapper = depMapper;
        this.chunkMapper = chunkMapper;
        this.masteryMapper = masteryMapper;
        this.snapshotMapper = snapshotMapper;
        this.socraticMessageMapper = socraticMessageMapper;
        this.aiClient = aiClient;
        this.fsrsService = fsrsService;
        this.objectMapper = objectMapper;
    }

    @PostMapping("/questions/{id}/socratic")
    public ApiResponse<Map<String, Object>> socratic(@PathVariable Long id,
                                                     @RequestBody(required = false) Map<String, Object> body) {
        Question q = questionMapper.selectById(id);
        if (q == null) {
            throw new BizException(404, "题目不存在");
        }
        ParseTask task = taskMapper.selectById(q.getTaskId());
        String subject = task != null && task.getSubject() != null ? task.getSubject() : "math_high";
        int step = 1;
        String userThought = "";
        if (body != null) {
            Object sObj = body.get("step");
            if (sObj instanceof Number n) {
                step = Math.max(1, Math.min(3, n.intValue()));
            }
            Object tObj = body.get("userThought");
            if (tObj != null) {
                userThought = String.valueOf(tObj).trim();
                if (userThought.length() > 2000) {
                    userThought = userThought.substring(0, 2000);
                }
            }
        }

        List<String> kpCodes = questionKpMapper.selectList(new LambdaQueryWrapper<QuestionKp>()
                        .eq(QuestionKp::getQuestionId, id))
                .stream().map(QuestionKp::getKpCode).distinct().toList();
        String primaryKp = kpCodes.isEmpty() ? "" : kpCodes.get(0);
        KnowledgePoint kpEntity = primaryKp.isEmpty() ? null
                : kpMapper.selectOne(new LambdaQueryWrapper<KnowledgePoint>().eq(KnowledgePoint::getCode, primaryKp));
        String kpName = kpEntity != null ? kpEntity.getName() : primaryKp;

        QuestionAnalysis qa = analysisMapper.selectOne(new LambdaQueryWrapper<QuestionAnalysis>()
                .eq(QuestionAnalysis::getQuestionId, id));
        String errorType = qa != null && qa.getErrorType() != null ? qa.getErrorType().trim() : "";

        List<String> prereqNames = new ArrayList<>();
        if (!primaryKp.isEmpty()) {
            for (KpDependency dep : depMapper.selectList(new LambdaQueryWrapper<KpDependency>()
                    .eq(KpDependency::getTopicId, primaryKp))) {
                KnowledgePoint p = kpMapper.selectOne(new LambdaQueryWrapper<KnowledgePoint>()
                        .eq(KnowledgePoint::getCode, dep.getPrerequisiteId()));
                prereqNames.add(p != null ? p.getName() : dep.getPrerequisiteId());
            }
        }

        List<SocraticMessage> priorMessages = new ArrayList<>(socraticMessageMapper.selectList(
                new LambdaQueryWrapper<SocraticMessage>()
                        .eq(SocraticMessage::getQuestionId, id)
                        .orderByDesc(SocraticMessage::getId)
                        .last("LIMIT 20")));
        java.util.Collections.reverse(priorMessages);
        List<Map<String, Object>> history = new ArrayList<>();
        for (SocraticMessage message : priorMessages) {
            if (message.getContent() == null || message.getContent().isBlank()) {
                continue;
            }
            Map<String, Object> item = new LinkedHashMap<>();
            item.put("role", message.getRole());
            item.put("content", message.getContent());
            history.add(item);
        }
        int roundCount = (int) priorMessages.stream()
                .filter(message -> "assistant".equals(message.getRole())).count() + 1;

        // 优先经 HMAC 调用 AI 服务真实千问苏格拉底接口
        Map<String, Object> aiPayload = new LinkedHashMap<>();
        aiPayload.put("stem", q.getStem() == null ? "" : q.getStem());
        aiPayload.put("studentAnswer", q.getAnswerText() == null ? "" : q.getAnswerText());
        aiPayload.put("errorType", errorType);
        aiPayload.put("kpName", kpName);
        aiPayload.put("subject", subject);
        aiPayload.put("step", step);
        aiPayload.put("userThought", userThought);
        aiPayload.put("prereqs", prereqNames);
        aiPayload.put("history", history);
        Map<String, Object> liveResp = aiClient.socratic(aiPayload, task != null ? task.getTraceId() : "socratic");
        if (liveResp != null && liveResp.containsKey("guide")) {
            persistSocraticTurn(id, step, userThought, liveResp);
            return ApiResponse.ok(liveResp);
        }

        // 本地离线兜底（基于本学科知识卡片 + 先修链确定性三阶启发）
        List<KpChunk> chunks = primaryKp.isEmpty() ? List.of()
                : chunkMapper.selectList(new LambdaQueryWrapper<KpChunk>().eq(KpChunk::getKpCode, primaryKp));
        KpChunk primaryChunk = chunks.isEmpty() ? null : chunks.get(0);
        String basis = primaryChunk != null && primaryChunk.getContent() != null
                ? primaryChunk.getContent()
                : "回归「" + (kpName.isEmpty() ? "本考点" : kpName) + "」的核心定义与边界条件。";
        String ack = userThought.isEmpty() ? "" : "你提到的思路「" + userThought + "」抓住了关键方向。";
        String prereqHint = prereqNames.isEmpty() ? "" : "（关联前置概念：" + String.join(" → ", prereqNames) + "）";
        String roundPrefix = roundCount > 1 ? "我们已连续对话 " + roundCount + " 轮，" : "";

        String stepTitle;
        String guide;
        String question;
        if (step == 1) {
            stepTitle = "审题与前置定位";
            // 正确/未批改的题没有错因：这时不硬贴一个错因标签，改说关键步骤完整性
            String riskHint = errorType.isEmpty()
                    ? "本题重点是关键推导步骤的完整性"
                    : "本题易触发「" + errorType + "」";
            guide = roundPrefix + ack + "先不急着出最终答案。" + riskHint + prereqHint
                    + "，请对照题干重新核查隐含约束或前提条件，看看原卷作答的第一步漏掉了哪个前提？";
            question = "在「" + (kpName.isEmpty() ? "本题" : kpName) + "」的适用前提中，最容易被忽略的边界条件是什么？";
        } else if (step == 2) {
            stepTitle = "方法破冰脚手架";
            guide = roundPrefix + ack + "切入点已经很清晰！依据权威知识卡片骨架：" + basis
                    + "。请先列出第一步核心关系式或关键判别条件，暂不直接化简最终答案。";
            question = "将题干已知量代入该核心关系后，决定下一步分支的关键量是什么？";
        } else {
            stepTitle = "核对溯源拆解";
            String errorLabel = errorType.isEmpty() ? "本题核心思路偏差" : "原卷「" + errorType + "」偏差";
            guide = roundPrefix + ack + "完整溯源拆解：核心依据为「" + basis + "」。针对" + errorLabel
                    + "，规范路径是先核验前提定义域/边界，再代入核心关系推导并回代验证。";
            question = "合上解析后，你能总结出下次遇到同类题的「第一避坑检查项」吗？";
        }

        Map<String, Object> fallback = new LinkedHashMap<>();
        fallback.put("step", step);
        fallback.put("stepTitle", stepTitle);
        fallback.put("guide", guide);
        fallback.put("question", question);
        fallback.put("focusPoint", kpName.isEmpty() ? stepTitle : kpName);
        fallback.put("citations", primaryChunk != null ? List.of(primaryChunk.getChunkCode()) : List.of());
        fallback.put("spoilerFree", step < 3);
        fallback.put("model", "local_knowledge_guard");
        fallback.put("roundCount", roundCount);
        persistSocraticTurn(id, step, userThought, fallback);
        return ApiResponse.ok(fallback);
    }

    @GetMapping("/questions/{id}/socratic/history")
    public ApiResponse<Map<String, Object>> socraticHistory(@PathVariable Long id) {
        requireQuestion(id);
        List<Map<String, Object>> messages = new ArrayList<>();
        int assistantCount = 0;
        for (SocraticMessage message : socraticMessageMapper.selectList(
                new LambdaQueryWrapper<SocraticMessage>()
                        .eq(SocraticMessage::getQuestionId, id)
                        .orderByAsc(SocraticMessage::getId))) {
            if ("assistant".equals(message.getRole())) {
                assistantCount++;
            }
            Map<String, Object> item = new LinkedHashMap<>();
            item.put("id", message.getId());
            item.put("role", message.getRole());
            item.put("step", message.getStep());
            item.put("content", message.getContent());
            item.put("questionPrompt", message.getQuestionPrompt());
            item.put("citationsJson", message.getCitationsJson());
            item.put("spoilerFree", Integer.valueOf(1).equals(message.getSpoilerFree()));
            item.put("model", message.getModel());
            item.put("createdAt", message.getCreatedAt());
            messages.add(item);
        }
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("questionId", id);
        result.put("messages", messages);
        result.put("roundCount", assistantCount);
        return ApiResponse.ok(result);
    }

    @DeleteMapping("/questions/{id}/socratic/history")
    public ApiResponse<Map<String, Object>> clearSocraticHistory(@PathVariable Long id) {
        requireQuestion(id);
        int deleted = socraticMessageMapper.delete(new LambdaQueryWrapper<SocraticMessage>()
                .eq(SocraticMessage::getQuestionId, id));
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("questionId", id);
        result.put("deleted", deleted);
        result.put("roundCount", 0);
        return ApiResponse.ok(result);
    }

    private Question requireQuestion(Long id) {
        Question question = questionMapper.selectById(id);
        if (question == null) {
            throw new BizException(404, "题目不存在");
        }
        return question;
    }

    private void persistSocraticTurn(Long questionId, int step, String userThought,
                                     Map<String, Object> response) {
        Long userId = UserContext.getUserId();
        LocalDateTime now = LocalDateTime.now();
        if (userThought != null && !userThought.isBlank()) {
            SocraticMessage userMessage = new SocraticMessage();
            userMessage.setUserId(userId);
            userMessage.setQuestionId(questionId);
            userMessage.setRole("user");
            userMessage.setStep(step);
            userMessage.setContent(userThought);
            userMessage.setSpoilerFree(1);
            userMessage.setCreatedAt(now);
            socraticMessageMapper.insert(userMessage);
        }

        SocraticMessage assistant = new SocraticMessage();
        assistant.setUserId(userId);
        assistant.setQuestionId(questionId);
        assistant.setRole("assistant");
        assistant.setStep(step);
        assistant.setContent(stringValue(response.get("guide")));
        assistant.setQuestionPrompt(stringValue(response.get("question")));
        Object citations = response.get("citations");
        try {
            assistant.setCitationsJson(objectMapper.writeValueAsString(
                    citations == null ? List.of() : citations));
        } catch (Exception ignored) {
            assistant.setCitationsJson("[]");
        }
        assistant.setSpoilerFree(Boolean.TRUE.equals(response.get("spoilerFree")) ? 1 : 0);
        assistant.setModel(stringValue(response.get("model")));
        assistant.setCreatedAt(now);
        socraticMessageMapper.insert(assistant);
    }

    private String stringValue(Object value) {
        return value == null ? "" : String.valueOf(value);
    }

    @PostMapping("/variants/{id}/practice")
    @org.springframework.transaction.annotation.Transactional(rollbackFor = Exception.class)
    public ApiResponse<Map<String, Object>> practiceVariant(@PathVariable Long id,
                                                            @RequestBody(required = false) Map<String, Object> body) {
        VariantQuestion variant = variantMapper.selectById(id);
        if (variant == null) {
            throw new BizException(404, "变式题不存在");
        }

        String userAnswer = body == null ? "" : stringValue(body.get("userAnswer")).trim();
        boolean aiMode = !userAnswer.isBlank();
        String verdict;
        int score;
        String errorStep = "";
        String feedback = "";
        String improvementTip = "";
        String model = "self_report";
        if (aiMode) {
            Map<String, Object> grade = gradeAnswer(variant, userAnswer);
            score = Math.max(0, Math.min(100, intValue(grade.get("score"), 0)));
            verdict = String.valueOf(grade.getOrDefault("verdict", "")).trim().toLowerCase();
            if (!List.of("correct", "partial", "wrong").contains(verdict)) {
                verdict = score >= 80 ? "correct" : (score >= 45 ? "partial" : "wrong");
            }
            errorStep = stringValue(grade.get("errorStep"));
            feedback = stringValue(grade.get("feedback"));
            improvementTip = stringValue(grade.get("improvementTip"));
            String gm = stringValue(grade.get("model"));
            model = gm.isEmpty() ? "ai_grader" : gm;
        } else {
            verdict = body == null ? "" : stringValue(body.get("result")).trim().toLowerCase();
            if (!"correct".equals(verdict) && !"wrong".equals(verdict)) {
                throw new BizException(400, "result 必须为 correct 或 wrong");
            }
            score = "correct".equals(verdict) ? 100 : 25;
        }

        double ratio = score / 100.0;
        String kpCode = variant.getKpCode();
        MasteryResult mastery = applyMastery(kpCode, variant.getTaskId(), ratio);

        boolean autoEnqueued = false;
        if (("wrong".equals(verdict) || "partial".equals(verdict)) && variant.getQuestionId() != null) {
            try {
                autoEnqueued = fsrsService.enqueue(variant.getQuestionId()).added();
            } catch (Exception ignored) {
                autoEnqueued = false;
            }
        }

        Map<String, Object> resp = new LinkedHashMap<>();
        resp.put("variantId", id);
        resp.put("kpCode", kpCode);
        resp.put("result", verdict);
        resp.put("verdict", verdict);
        resp.put("score", score);
        resp.put("isCorrect", "correct".equals(verdict));
        resp.put("errorStep", errorStep);
        resp.put("feedback", feedback);
        resp.put("improvementTip", improvementTip);
        resp.put("model", model);
        resp.put("masteryBefore", mastery.before());
        resp.put("masteryAfter", mastery.after());
        resp.put("autoEnqueuedReview", autoEnqueued);
        resp.put("message", switch (verdict) {
            case "correct" -> "变式巩固成功，知识点掌握度已实时提升";
            case "partial" -> "作答部分正确，已记录卡壳信号并自动加入复习队列";
            default -> "已记录卡壳信号，建议回看先修根因或进入苏格拉底引导";
        });
        return ApiResponse.ok(resp);
    }

    private Map<String, Object> gradeAnswer(VariantQuestion variant, String userAnswer) {
        Question question = variant.getQuestionId() == null ? null
                : questionMapper.selectById(variant.getQuestionId());
        ParseTask task = question == null ? null : taskMapper.selectById(question.getTaskId());
        String kpName = "";
        if (variant.getKpCode() != null) {
            KnowledgePoint kp = kpMapper.selectOne(new LambdaQueryWrapper<KnowledgePoint>()
                    .eq(KnowledgePoint::getCode, variant.getKpCode()));
            kpName = kp != null && kp.getName() != null ? kp.getName() : variant.getKpCode();
        }
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("stem", variant.getStem());
        payload.put("referenceAnswer", variant.getAnswer());
        payload.put("referenceExplanation", variant.getExplanation());
        payload.put("userAnswer", userAnswer);
        payload.put("kpName", kpName);
        payload.put("subject", task == null || task.getSubject() == null ? "math_high" : task.getSubject());
        Map<String, Object> grade = aiClient.gradeVariant(
                payload, "variant-" + variant.getId());
        if (grade != null && grade.get("score") instanceof Number) {
            return grade;
        }
        return localGrade(variant, userAnswer, kpName);
    }

    private Map<String, Object> localGrade(VariantQuestion variant, String userAnswer, String kpName) {
        String reference = stringValue(variant.getAnswer()) + " "
                + stringValue(variant.getExplanation()) + " " + kpName;
        String[] terms = reference.split("[，,。；;、\\s（）()\\[\\]【】]+");
        double termTotal = 0;
        int termCount = 0;
        for (String raw : terms) {
            String term = raw.trim();
            if (term.length() < 2) {
                continue;
            }
            termCount++;
            if (userAnswer.contains(term)) {
                termTotal += 1.0;
                continue;
            }
            Set<Character> chars = new HashSet<>();
            for (char ch : term.toCharArray()) {
                if (!Character.isWhitespace(ch)) {
                    chars.add(ch);
                }
            }
            if (chars.isEmpty()) {
                continue;
            }
            int hit = 0;
            for (char ch : chars) {
                if (userAnswer.indexOf(ch) >= 0) {
                    hit++;
                }
            }
            termTotal += (double) hit / chars.size();
        }
        double coverage;
        if (termCount == 0) {
            String normUser = userAnswer == null ? "" : userAnswer.replaceAll("\\s+", "");
            String normRef = stringValue(variant.getAnswer()).replaceAll("\\s+", "");
            coverage = !normUser.isEmpty() && normUser.equals(normRef) ? 1.0 : 0.0;
        } else {
            coverage = termTotal / termCount;
        }

        Set<String> refNumbers = numbers(stringValue(variant.getAnswer()));
        Set<String> userNumbers = numbers(userAnswer);
        double numberRatio = refNumbers.isEmpty() ? coverage
                : (double) intersect(refNumbers, userNumbers) / refNumbers.size();
        int score = (int) Math.round(Math.max(0.0, Math.min(1.0, 0.65 * coverage + 0.35 * numberRatio)) * 100);

        String verdict;
        String errorStep;
        String feedback;
        String tip;
        if (score >= 80) {
            verdict = "correct";
            errorStep = "";
            feedback = "关键结论与参考要素匹配度较高（" + score + "/100），解题方向正确。";
            tip = "保持当前步骤，并补写一步回代或边界校验。";
        } else if (score >= 45) {
            verdict = "partial";
            errorStep = "关键步骤或结论不完整";
            feedback = "已抓到部分关键要素（" + score + "/100），但推导或结论仍不完整。";
            tip = "对照参考解析补齐缺失的关系式或边界条件，再复述一次完整路径。";
        } else {
            verdict = "wrong";
            errorStep = "关键概念或数值未命中";
            feedback = "作答与参考答案关键要素重合度低（" + score + "/100），暂未形成有效解题路径。";
            tip = "先回到「" + (kpName.isEmpty() ? "本考点" : kpName) + "」定义与核心公式，写出第一步关系式再计算。";
        }
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("score", score);
        result.put("verdict", verdict);
        result.put("isCorrect", "correct".equals(verdict));
        result.put("errorStep", errorStep);
        result.put("feedback", feedback);
        result.put("improvementTip", tip);
        result.put("model", "local_deterministic");
        return result;
    }

    private Set<String> numbers(String text) {
        Set<String> values = new HashSet<>();
        java.util.regex.Matcher matcher = java.util.regex.Pattern
                .compile("-?\\d+(?:\\.\\d+)?").matcher(text == null ? "" : text);
        while (matcher.find()) {
            values.add(matcher.group());
        }
        return values;
    }

    private int intersect(Set<String> left, Set<String> right) {
        int count = 0;
        for (String item : left) {
            if (right.contains(item)) {
                count++;
            }
        }
        return count;
    }

    private MasteryResult applyMastery(String kpCode, Long taskId, double ratio) {
        if (kpCode == null || kpCode.isBlank()) {
            return new MasteryResult(null, BigDecimal.valueOf(ratio).setScale(3, RoundingMode.HALF_UP));
        }
        double deltaEvidence = 0.6;
        Long userId = UserContext.getUserId();
        LocalDateTime now = LocalDateTime.now();
        Mastery existing = masteryMapper.selectOne(new LambdaQueryWrapper<Mastery>()
                .eq(Mastery::getKpCode, kpCode));
        BigDecimal before = existing == null ? null : existing.getScore();
        double after = before == null
                ? (ratio * deltaEvidence + 0.5) / (deltaEvidence + 1.0)
                : Math.max(0.0, Math.min(1.0, 0.25 * ratio + 0.75 * before.doubleValue()));
        BigDecimal afterVal = BigDecimal.valueOf(after).setScale(3, RoundingMode.HALF_UP);
        double ev = (existing == null || existing.getEvidence() == null ? 0.0 : existing.getEvidence().doubleValue()) + deltaEvidence;
        BigDecimal evVal = BigDecimal.valueOf(ev).setScale(2, RoundingMode.HALF_UP);
        String evStatus = ev >= 2.0 ? "sufficient" : "insufficient";

        if (existing == null) {
            Mastery mastery = new Mastery();
            mastery.setUserId(userId);
            mastery.setKpCode(kpCode);
            mastery.setScore(afterVal);
            mastery.setEvidence(evVal);
            mastery.setEvidenceStatus(evStatus);
            mastery.setUpdatedAt(now);
            try {
                masteryMapper.insert(mastery);
            } catch (DuplicateKeyException ex) {
                Mastery concurrent = masteryMapper.selectOne(new LambdaQueryWrapper<Mastery>()
                        .eq(Mastery::getKpCode, kpCode));
                if (concurrent == null) {
                    throw ex;
                }
                before = concurrent.getScore();
                double curBefore = before == null ? 0.5 : before.doubleValue();
                afterVal = BigDecimal.valueOf(Math.max(0.0, Math.min(1.0, 0.25 * ratio + 0.75 * curBefore)))
                        .setScale(3, RoundingMode.HALF_UP);
                double curEv = (concurrent.getEvidence() == null ? 0.0 : concurrent.getEvidence().doubleValue()) + deltaEvidence;
                evVal = BigDecimal.valueOf(curEv).setScale(2, RoundingMode.HALF_UP);
                evStatus = curEv >= 2.0 ? "sufficient" : "insufficient";
                concurrent.setScore(afterVal);
                concurrent.setEvidence(evVal);
                concurrent.setEvidenceStatus(evStatus);
                concurrent.setUpdatedAt(now);
                masteryMapper.updateById(concurrent);
            }
        } else {
            existing.setScore(afterVal);
            existing.setEvidence(evVal);
            existing.setEvidenceStatus(evStatus);
            existing.setUpdatedAt(now);
            masteryMapper.updateById(existing);
        }

        MasterySnapshot snapshot = new MasterySnapshot();
        snapshot.setUserId(userId);
        snapshot.setTaskId(taskId);
        snapshot.setKpCode(kpCode);
        snapshot.setExamScore(BigDecimal.valueOf(ratio).setScale(3, RoundingMode.HALF_UP));
        snapshot.setMasteryBefore(before);
        snapshot.setMasteryAfter(afterVal);
        snapshot.setCreatedAt(now);
        snapshotMapper.insert(snapshot);
        return new MasteryResult(before, afterVal);
    }

    private int intValue(Object value, int fallback) {
        return value instanceof Number number ? number.intValue() : fallback;
    }

    private record MasteryResult(BigDecimal before, BigDecimal after) {
    }
}
