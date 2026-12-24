package com.zhiyue.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.zhiyue.common.UserContext;
import com.zhiyue.entity.KnowledgePoint;
import com.zhiyue.entity.KpDependency;
import com.zhiyue.entity.Mastery;
import com.zhiyue.entity.MasterySnapshot;
import com.zhiyue.entity.ParseTask;
import com.zhiyue.entity.Question;
import com.zhiyue.entity.QuestionAnalysis;
import com.zhiyue.entity.ReviewItem;
import com.zhiyue.entity.StudyPlanCheckin;
import com.zhiyue.entity.SubjectConfig;
import com.zhiyue.mapper.KnowledgePointMapper;
import com.zhiyue.mapper.KpDependencyMapper;
import com.zhiyue.mapper.MasteryMapper;
import com.zhiyue.mapper.MasterySnapshotMapper;
import com.zhiyue.mapper.ParseTaskMapper;
import com.zhiyue.mapper.QuestionAnalysisMapper;
import com.zhiyue.mapper.QuestionMapper;
import com.zhiyue.mapper.ReviewItemMapper;
import com.zhiyue.mapper.StudyPlanCheckinMapper;
import com.zhiyue.mapper.SubjectConfigMapper;
import org.springframework.stereotype.Service;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

/**
 * 个人认知画像与元认知 7 日提分攻坚处方计算引擎（纯确定性公式 + 多租户严格隔离）。
 */
@Service
public class LearnerProfileService {

    private static final long INSIGHT_TTL_MS = 5 * 60 * 1000L;
    private static final long FALLBACK_TTL_MS = 60 * 1000L;
    private static final int MAX_INSIGHT_CACHE = 512;
    private static final int LOCK_STRIPES = 64;

    private final Map<String, CachedInsight> insightCache =
            java.util.Collections.synchronizedMap(new LinkedHashMap<>(64, 0.75f, true) {
                @Override
                protected boolean removeEldestEntry(Map.Entry<String, CachedInsight> eldest) {
                    return size() > MAX_INSIGHT_CACHE;
                }
            });
    private final Object[] insightLockStripes = createLockStripes();

    private static Object[] createLockStripes() {
        Object[] stripes = new Object[LOCK_STRIPES];
        for (int i = 0; i < LOCK_STRIPES; i++) {
            stripes[i] = new Object();
        }
        return stripes;
    }

    private record CachedInsight(Map<String, Object> value, long expiresAt) {
    }

    private final ParseTaskMapper taskMapper;
    private final QuestionMapper questionMapper;
    private final QuestionAnalysisMapper analysisMapper;
    private final MasteryMapper masteryMapper;
    private final MasterySnapshotMapper snapshotMapper;
    private final ReviewItemMapper reviewMapper;
    private final KnowledgePointMapper kpMapper;
    private final KpDependencyMapper depMapper;
    private final StudyPlanCheckinMapper checkinMapper;
    private final SubjectConfigMapper subjectConfigMapper;
    private final AiClient aiClient;

    public LearnerProfileService(ParseTaskMapper taskMapper,
                                 QuestionMapper questionMapper,
                                 QuestionAnalysisMapper analysisMapper,
                                 MasteryMapper masteryMapper,
                                 MasterySnapshotMapper snapshotMapper,
                                 ReviewItemMapper reviewMapper,
                                 KnowledgePointMapper kpMapper,
                                 KpDependencyMapper depMapper,
                                 StudyPlanCheckinMapper checkinMapper,
                                 SubjectConfigMapper subjectConfigMapper,
                                 AiClient aiClient) {
        this.taskMapper = taskMapper;
        this.questionMapper = questionMapper;
        this.analysisMapper = analysisMapper;
        this.masteryMapper = masteryMapper;
        this.snapshotMapper = snapshotMapper;
        this.reviewMapper = reviewMapper;
        this.kpMapper = kpMapper;
        this.depMapper = depMapper;
        this.checkinMapper = checkinMapper;
        this.subjectConfigMapper = subjectConfigMapper;
        this.aiClient = aiClient;
    }

    public Map<String, Object> overview(String subject) {
        return overview(subject, true);
    }

    public Map<String, Object> overview(String subject, boolean includeAiInsight) {
        String sub = (subject == null || subject.isBlank() || "all".equalsIgnoreCase(subject)) ? null : subject.trim();
        Long userId = UserContext.getUserId();

        List<ParseTask> tasks = taskMapper.selectList(new LambdaQueryWrapper<ParseTask>()
                .eq(sub != null, ParseTask::getSubject, sub));
        Set<Long> taskIds = new HashSet<>();
        for (ParseTask t : tasks) {
            taskIds.add(t.getId());
        }

        List<Question> questions = taskIds.isEmpty()
                ? List.of()
                : questionMapper.selectList(new LambdaQueryWrapper<Question>().in(Question::getTaskId, taskIds));
        List<QuestionAnalysis> analyses = taskIds.isEmpty()
                ? List.of()
                : analysisMapper.selectList(new LambdaQueryWrapper<QuestionAnalysis>().in(QuestionAnalysis::getTaskId, taskIds));

        List<KnowledgePoint> allKps = kpMapper.selectList(new LambdaQueryWrapper<KnowledgePoint>()
                .eq(sub != null, KnowledgePoint::getSubject, sub));
        Map<String, KnowledgePoint> kpByCode = new HashMap<>();
        for (KnowledgePoint kp : allKps) {
            kpByCode.put(kp.getCode(), kp);
        }

        List<Mastery> masteries = masteryMapper.selectList(null).stream()
                .filter(m -> sub == null || kpByCode.containsKey(m.getKpCode()))
                .toList();

        List<MasterySnapshot> snapshots = snapshotMapper.selectList(new LambdaQueryWrapper<MasterySnapshot>()
                        .orderByAsc(MasterySnapshot::getCreatedAt)).stream()
                .filter(s -> sub == null || kpByCode.containsKey(s.getKpCode()))
                .toList();

        Set<Long> qIds = new HashSet<>();
        for (Question q : questions) {
            qIds.add(q.getId());
        }
        List<ReviewItem> reviews = reviewMapper.selectList(null).stream()
                .filter(r -> sub == null || (r.getQuestionId() != null && qIds.contains(r.getQuestionId())))
                .toList();

        // 下游解锁计数（某知识点作为多少下游知识点的先修前提）
        List<KpDependency> deps = depMapper.selectList(null);
        Map<String, Integer> downstreamCount = new HashMap<>();
        Map<String, List<String>> prereqByKp = new HashMap<>();
        for (KpDependency d : deps) {
            if (d.getPrerequisiteId() != null) {
                downstreamCount.merge(d.getPrerequisiteId(), 1, Integer::sum);
            }
            if (d.getTopicId() != null && d.getPrerequisiteId() != null) {
                prereqByKp.computeIfAbsent(d.getTopicId(), k -> new ArrayList<>()).add(d.getPrerequisiteId());
            }
        }

        // 1. 错因基因分布（只统计错题：正确/未批改的题没有错因，不能默认塞进「概念混淆」）
        Set<Long> wrongQuestionIds = new HashSet<>();
        for (Question question : questions) {
            if ("wrong".equals(question.getMarkType()) || "half".equals(question.getMarkType())) {
                wrongQuestionIds.add(question.getId());
            }
        }
        Map<String, Integer> errCounts = new LinkedHashMap<>();
        for (QuestionAnalysis qa : analyses) {
            if (!wrongQuestionIds.contains(qa.getQuestionId())) {
                continue;
            }
            String et = (qa.getErrorType() == null || qa.getErrorType().isBlank()) ? "未归因" : qa.getErrorType().trim();
            errCounts.merge(et, 1, Integer::sum);
        }
        int totalErrors = errCounts.values().stream().mapToInt(Integer::intValue).sum();
        List<Map<String, Object>> errorDna = errCounts.entrySet().stream()
                .sorted(Map.Entry.<String, Integer>comparingByValue().reversed())
                .map(e -> {
                    Map<String, Object> m = new LinkedHashMap<>();
                    m.put("type", e.getKey());
                    m.put("count", e.getValue());
                    m.put("ratio", totalErrors > 0 ? round1(e.getValue() * 100.0 / totalErrors) : 0.0);
                    return m;
                }).toList();

        // 2. 基础统计
        int wrongOrHalf = (int) questions.stream()
                .filter(q -> "wrong".equals(q.getMarkType()) || "half".equals(q.getMarkType()))
                .count();
        int reviewedCount = (int) questions.stream()
                .filter(q -> Integer.valueOf(1).equals(q.getIsReviewed()))
                .count();
        boolean noData = tasks.isEmpty() && masteries.isEmpty() && reviews.isEmpty();
        double avgMastery = noData ? 0.0
                : (masteries.isEmpty() ? 0.0
                        : masteries.stream().mapToDouble(m -> m.getScore() == null ? 0.0 : m.getScore().doubleValue()).average().orElse(0.0));
        LocalDateTime now = LocalDateTime.now();
        int dueReviews = (int) reviews.stream()
                .filter(r -> r.getDueAt() == null || !r.getDueAt().isAfter(now))
                .count();
        double avgStability = reviews.isEmpty() ? 0.0
                : reviews.stream().mapToDouble(r -> r.getStability() == null ? 1.0 : r.getStability().doubleValue()).average().orElse(0.0);

        // 3. 五维认知能力雷达（0-100，确定性公式；零记录时不虚构高分）
        int conceptErr = errCounts.getOrDefault("概念混淆", 0) + errCounts.getOrDefault("概念不清", 0);
        int calcErr = errCounts.getOrDefault("计算失误", 0) + errCounts.getOrDefault("步骤遗漏", 0);
        double conceptScore = noData ? 0.0 : clampScore(avgMastery * 100.0 - (totalErrors > 0 ? (conceptErr * 28.0 / totalErrors) : 0) + 12);
        double calcScore = noData ? 0.0 : clampScore(86.0 - (totalErrors > 0 ? (calcErr * 36.0 / totalErrors) : 0) - (questions.isEmpty() ? 0 : wrongOrHalf * 10.0 / questions.size()));

        double positiveGain = 0;
        int gainSamples = 0;
        for (MasterySnapshot s : snapshots) {
            if (s.getMasteryBefore() != null && s.getMasteryAfter() != null) {
                positiveGain += (s.getMasteryAfter().doubleValue() - s.getMasteryBefore().doubleValue());
                gainSamples++;
            }
        }
        double transferScore = noData ? 0.0 : clampScore(58.0 + avgMastery * 26.0 + (gainSamples > 0 ? positiveGain * 80.0 / gainSamples : 4.0));

        // 前置基础牢固度：检查作为先修节点的知识点掌握均分
        List<Double> prereqScores = new ArrayList<>();
        for (Mastery m : masteries) {
            if (downstreamCount.getOrDefault(m.getKpCode(), 0) > 0 && m.getScore() != null) {
                prereqScores.add(m.getScore().doubleValue());
            }
        }
        double foundationBase = prereqScores.isEmpty()
                ? avgMastery
                : prereqScores.stream().mapToDouble(Double::doubleValue).average().orElse(avgMastery);
        double foundationScore = noData ? 0.0 : clampScore(foundationBase * 100.0 + 6.0);

        double onTimeRatio = reviews.isEmpty() ? 0.0 : Math.max(0.25, 1.0 - (dueReviews * 0.45 / Math.max(1, reviews.size())));
        double memoryScore = noData ? 0.0 : clampScore(Math.min(100.0, 42.0 + Math.log1p(avgStability) * 22.0) * 0.65 + onTimeRatio * 35.0);

        List<Map<String, Object>> dimensions = List.of(
                dim("概念精准度", conceptScore, "基于知识点掌握度与概念混淆错题占比综合计算"),
                dim("运算稳定性", calcScore, "基于计算失误/步骤遗漏错题占比与批改得分率计算"),
                dim("知识迁移力", transferScore, "基于跨次测验掌握度斜率与变式迁移表现计算"),
                dim("前置基础牢固度", foundationScore, "基于先修根因节点平均掌握度计算"),
                dim("记忆保持力", memoryScore, "基于 FSRS 平均稳定性与按期复习完成率计算")
        );

        // 4. 高杠杆提分靶点（薄弱度 × 先修解锁下游数）
        List<Map<String, Object>> leverageTargets = masteries.stream()
                .map(m -> {
                    double score = m.getScore() == null ? 0.5 : m.getScore().doubleValue();
                    int unlocked = downstreamCount.getOrDefault(m.getKpCode(), 0);
                    double leverage = (1.0 - score) * (1.0 + 0.35 * unlocked);
                    KnowledgePoint kp = kpByCode.get(m.getKpCode());
                    Map<String, Object> item = new LinkedHashMap<>();
                    item.put("kpCode", m.getKpCode());
                    item.put("kpName", kp != null ? kp.getName() : m.getKpCode());
                    item.put("chapter", kp != null && kp.getChapter() != null ? kp.getChapter() : "核心专题");
                    item.put("subject", kp != null && kp.getSubject() != null ? kp.getSubject() : (sub == null ? "math_high" : sub));
                    item.put("mastery", round3(score));
                    item.put("downstreamCount", unlocked);
                    item.put("leverageScore", round2(leverage * 100.0));
                    item.put("prereqCodes", prereqByKp.getOrDefault(m.getKpCode(), List.of()));
                    return item;
                })
                .sorted(Comparator.comparingDouble((Map<String, Object> m) -> ((Number) m.get("leverageScore")).doubleValue()).reversed())
                .limit(6)
                .toList();

        // 5. 确定性学习者认知原型
        Map<String, Object> archetype = classifyArchetype(conceptScore, calcScore, foundationScore, memoryScore, avgMastery, leverageTargets);

        // 6. 7 日个性化攻坚处方
        List<Map<String, Object>> studyPlan = buildSevenDayPlan(leverageTargets, dueReviews);

        Map<String, Object> stats = new LinkedHashMap<>();
        stats.put("userId", userId);
        stats.put("subject", sub == null ? "all" : sub);
        stats.put("totalTasks", tasks.size());
        stats.put("totalQuestions", questions.size());
        stats.put("wrongOrHalfCount", wrongOrHalf);
        stats.put("reviewedCount", reviewedCount);
        stats.put("avgMastery", round3(avgMastery));
        stats.put("dueReviewCount", dueReviews);
        stats.put("avgFsrsStability", round2(avgStability));

        Map<String, Object> planState = buildPlanState(sub);
        List<Map<String, Object>> subjectMatrix = buildSubjectMatrix();

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("archetype", archetype);
        result.put("dimensions", dimensions);
        result.put("errorDna", errorDna);
        result.put("leverageTargets", leverageTargets);
        result.put("studyPlan", studyPlan);
        result.put("stats", stats);
        result.put("planCheckins", planState.get("planCheckins"));
        result.put("completedDays", planState.get("completedDays"));
        result.put("streakDays", planState.get("streakDays"));
        result.put("subjectMatrix", subjectMatrix);
        if (includeAiInsight) {
            result.put("insight", buildInsight(sub, dimensions, archetype, errorDna, leverageTargets));
        } else {
            result.put("insight", Map.of("summary", "", "model", "skipped"));
        }
        return result;
    }

    public Map<String, Object> checkin(String subject, Integer planDay, Boolean checked, String note) {
        String sub = (subject == null || subject.isBlank() || "all".equalsIgnoreCase(subject.trim()))
                ? null : subject.trim();
        if (sub != null && sub.length() > 32) {
            sub = sub.substring(0, 32);
        }
        String cleanNote = note == null ? null : (note.length() > 500 ? note.substring(0, 500) : note);
        int day = Math.max(1, Math.min(7, planDay == null ? 1 : planDay));
        boolean flag = Boolean.TRUE.equals(checked);
        LocalDateTime now = LocalDateTime.now();
        if (sub == null) {
            if (!flag) {
                for (StudyPlanCheckin row : checkinMapper.selectList(new LambdaQueryWrapper<StudyPlanCheckin>()
                        .eq(StudyPlanCheckin::getPlanDay, day))) {
                    row.setChecked(0);
                    if (cleanNote != null) {
                        row.setNote(cleanNote);
                    }
                    row.setUpdatedAt(now);
                    checkinMapper.updateById(row);
                }
            } else {
                upsertCheckinRow("all", day, 1, cleanNote, now);
            }
        } else {
            upsertCheckinRow(sub, day, flag ? 1 : 0, cleanNote, now);
        }

        Map<String, Object> state = buildPlanState(sub);
        state.put("subject", sub == null ? "all" : sub);
        state.put("planDay", day);
        state.put("checked", flag);
        state.put("note", cleanNote);
        return state;
    }

    private void upsertCheckinRow(String subKey, int day, int checkedVal, String cleanNote, LocalDateTime now) {
        StudyPlanCheckin existing = checkinMapper.selectOne(new LambdaQueryWrapper<StudyPlanCheckin>()
                .eq(StudyPlanCheckin::getSubject, subKey)
                .eq(StudyPlanCheckin::getPlanDay, day));
        if (existing == null) {
            StudyPlanCheckin row = new StudyPlanCheckin();
            row.setUserId(UserContext.getUserId());
            row.setSubject(subKey);
            row.setPlanDay(day);
            row.setChecked(checkedVal);
            row.setNote(cleanNote);
            row.setUpdatedAt(now);
            try {
                checkinMapper.insert(row);
            } catch (org.springframework.dao.DuplicateKeyException ex) {
                StudyPlanCheckin concurrent = checkinMapper.selectOne(new LambdaQueryWrapper<StudyPlanCheckin>()
                        .eq(StudyPlanCheckin::getSubject, subKey)
                        .eq(StudyPlanCheckin::getPlanDay, day));
                if (concurrent != null) {
                    concurrent.setChecked(checkedVal);
                    if (cleanNote != null) {
                        concurrent.setNote(cleanNote);
                    }
                    concurrent.setUpdatedAt(now);
                    checkinMapper.updateById(concurrent);
                }
            }
        } else {
            existing.setChecked(checkedVal);
            if (cleanNote != null) {
                existing.setNote(cleanNote);
            }
            existing.setUpdatedAt(now);
            checkinMapper.updateById(existing);
        }
    }

    private Map<String, Object> buildPlanState(String sub) {
        boolean[] checkedDays = new boolean[8];
        for (StudyPlanCheckin row : checkinMapper.selectList(null)) {
            if (sub != null && !sub.equals(row.getSubject())) {
                continue;
            }
            int day = row.getPlanDay() == null ? 0 : row.getPlanDay();
            if (day >= 1 && day <= 7 && Integer.valueOf(1).equals(row.getChecked())) {
                checkedDays[day] = true;
            }
        }

        Map<String, Boolean> planCheckins = new LinkedHashMap<>();
        int completed = 0;
        int streak = 0;
        int current = 0;
        for (int day = 1; day <= 7; day++) {
            planCheckins.put("Day " + day, checkedDays[day]);
            if (checkedDays[day]) {
                completed++;
                current++;
                streak = Math.max(streak, current);
            } else {
                current = 0;
            }
        }

        Map<String, Object> state = new LinkedHashMap<>();
        state.put("planCheckins", planCheckins);
        state.put("completedDays", completed);
        state.put("streakDays", streak);
        return state;
    }

    private List<Map<String, Object>> buildSubjectMatrix() {
        List<ParseTask> allTasks = taskMapper.selectList(null);
        Map<String, List<ParseTask>> tasksBySubject = new LinkedHashMap<>();
        for (ParseTask task : allTasks) {
            String subject = task.getSubject() == null ? "unknown" : task.getSubject();
            tasksBySubject.computeIfAbsent(subject, key -> new ArrayList<>()).add(task);
        }

        Map<String, KnowledgePoint> kpByCode = new HashMap<>();
        for (KnowledgePoint kp : kpMapper.selectList(null)) {
            kpByCode.put(kp.getCode(), kp);
        }
        List<Mastery> allMasteries = masteryMapper.selectList(null);
        List<ReviewItem> allReviews = reviewMapper.selectList(null);
        Map<Long, ReviewItem> reviewByQuestion = new HashMap<>();
        for (ReviewItem review : allReviews) {
            reviewByQuestion.put(review.getQuestionId(), review);
        }
        List<Question> allQuestions = allTasks.isEmpty() ? List.of()
                : questionMapper.selectList(new LambdaQueryWrapper<Question>()
                        .in(Question::getTaskId, allTasks.stream().map(ParseTask::getId).toList()));
        Map<Long, List<Question>> questionsByTask = new HashMap<>();
        for (Question question : allQuestions) {
            questionsByTask.computeIfAbsent(question.getTaskId(), key -> new ArrayList<>()).add(question);
        }
        Map<String, String> subjectNames = new HashMap<>();
        for (SubjectConfig config : subjectConfigMapper.selectList(null)) {
            subjectNames.put(config.getSubjectCode(), config.getSubjectName());
        }
        LocalDateTime now = LocalDateTime.now();

        List<Map<String, Object>> matrix = new ArrayList<>();
        for (Map.Entry<String, List<ParseTask>> entry : tasksBySubject.entrySet()) {
            String subject = entry.getKey();
            List<Question> questions = new ArrayList<>();
            for (ParseTask task : entry.getValue()) {
                questions.addAll(questionsByTask.getOrDefault(task.getId(), List.of()));
            }
            Set<Long> questionIds = new HashSet<>();
            int wrongCount = 0;
            for (Question question : questions) {
                questionIds.add(question.getId());
                if ("wrong".equals(question.getMarkType()) || "half".equals(question.getMarkType())) {
                    wrongCount++;
                }
            }

            List<Double> masteryScores = new ArrayList<>();
            String topWeakKp = null;
            double lowest = Double.MAX_VALUE;
            for (Mastery mastery : allMasteries) {
                KnowledgePoint kp = kpByCode.get(mastery.getKpCode());
                if (kp == null || !subject.equals(kp.getSubject()) || mastery.getScore() == null) {
                    continue;
                }
                double score = mastery.getScore().doubleValue();
                masteryScores.add(score);
                if (score < lowest) {
                    lowest = score;
                    topWeakKp = kp.getName();
                }
            }
            double avgMastery = masteryScores.isEmpty() ? 0.0
                    : masteryScores.stream().mapToDouble(Double::doubleValue).average().orElse(0.0);
            int dueReviews = 0;
            for (Long questionId : questionIds) {
                ReviewItem review = reviewByQuestion.get(questionId);
                if (review != null && (review.getDueAt() == null || !review.getDueAt().isAfter(now))) {
                    dueReviews++;
                }
            }

            Map<String, Object> row = new LinkedHashMap<>();
            row.put("subject", subject);
            row.put("subjectName", subjectNames.getOrDefault(subject, subject));
            row.put("taskCount", entry.getValue().size());
            row.put("questionCount", questions.size());
            row.put("wrongCount", wrongCount);
            row.put("avgMastery", round3(avgMastery));
            row.put("dueReviewCount", dueReviews);
            row.put("topWeakKp", topWeakKp);
            matrix.add(row);
        }
        matrix.sort(Comparator.comparingInt(
                (Map<String, Object> row) -> ((Number) row.get("taskCount")).intValue()).reversed());
        return matrix;
    }

    @SuppressWarnings("unchecked")
    private Map<String, Object> buildInsight(String sub,
                                             List<Map<String, Object>> dimensions,
                                             Map<String, Object> archetype,
                                             List<Map<String, Object>> errorDna,
                                             List<Map<String, Object>> leverageTargets) {
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("subject", sub == null ? "all" : sub);
        payload.put("dimensions", dimensions);
        payload.put("archetype", archetype);
        payload.put("errorDna", errorDna);
        payload.put("leverageTargets", leverageTargets);

        String cacheKey = "u" + (UserContext.getUserId() == null ? 0 : UserContext.getUserId())
                + ":s" + (sub == null ? "all" : sub);
        CachedInsight cached = insightCache.get(cacheKey);
        long now = System.currentTimeMillis();
        if (cached != null && cached.expiresAt() > now) {
            return cached.value();
        }

        // 同一用户/学科并发未命中缓存时只放行一次外部 LLM 调用，其余请求等待后复用结果
        Object lock = insightLockStripes[Math.floorMod(cacheKey.hashCode(), LOCK_STRIPES)];
        synchronized (lock) {
            CachedInsight fresh = insightCache.get(cacheKey);
            long lockedNow = System.currentTimeMillis();
            if (fresh != null && fresh.expiresAt() > lockedNow) {
                return fresh.value();
            }
            Map<String, Object> remote = aiClient.profileInsight(
                    payload, "profile-" + (sub == null ? "all" : sub));
            if (remote != null
                    && remote.get("insights") instanceof List<?> insights && insights.size() >= 3
                    && remote.get("motto") != null
                    && remote.get("reviewRhythm") != null) {
                insightCache.put(cacheKey, new CachedInsight(remote, lockedNow + INSIGHT_TTL_MS));
                return remote;
            }
            Map<String, Object> local = localInsight(sub, dimensions, archetype, errorDna, leverageTargets);
            insightCache.put(cacheKey, new CachedInsight(local, lockedNow + FALLBACK_TTL_MS));
            return local;
        }
    }

    private Map<String, Object> localInsight(String sub,
                                             List<Map<String, Object>> dimensions,
                                             Map<String, Object> archetype,
                                             List<Map<String, Object>> errorDna,
                                             List<Map<String, Object>> leverageTargets) {
        Map<String, Object> weakest = dimensions.get(0);
        Map<String, Object> strongest = dimensions.get(0);
        for (Map<String, Object> dimension : dimensions) {
            int score = ((Number) dimension.get("score")).intValue();
            if (score < ((Number) weakest.get("score")).intValue()) {
                weakest = dimension;
            }
            if (score > ((Number) strongest.get("score")).intValue()) {
                strongest = dimension;
            }
        }
        Map<String, Object> topError = errorDna.isEmpty() ? Map.of() : errorDna.get(0);
        Map<String, Object> topTarget = leverageTargets.isEmpty() ? Map.of() : leverageTargets.get(0);

        String weakName = String.valueOf(weakest.get("name"));
        int weakScore = ((Number) weakest.get("score")).intValue();
        String strongName = String.valueOf(strongest.get("name"));
        int strongScore = ((Number) strongest.get("score")).intValue();
        String errorType = String.valueOf(topError.getOrDefault("type", "概念混淆"));
        int errorCount = topError.get("count") instanceof Number number ? number.intValue() : 0;
        double errorRatio = topError.get("ratio") instanceof Number number ? number.doubleValue() : 0.0;
        String kpName = String.valueOf(topTarget.getOrDefault("kpName",
                topTarget.getOrDefault("kpCode", weakName)));
        double targetMastery = topTarget.get("mastery") instanceof Number number ? number.doubleValue() : 0.0;
        int downstream = topTarget.get("downstreamCount") instanceof Number number ? number.intValue() : 0;

        List<Map<String, Object>> insights = new ArrayList<>();
        insights.add(insight(
                "先补最短板：" + weakName,
                "五维雷达中「" + weakName + "」当前 " + weakScore + "/100，是拉低总分的主要短板；"
                        + "相对优势在「" + strongName + "」（" + strongScore + "/100），可先用优势题型建立信心。",
                "五维雷达：" + weakName + " " + weakScore + "/100，" + strongName + " " + strongScore + "/100"));
        insights.add(insight(
                "错因画像：" + errorType + "是当前最大漏点",
                "错因 DNA 显示「" + errorType + "」出现 " + errorCount + " 次、占比 "
                        + String.format(Locale.ROOT, "%.1f", errorRatio) + "%；"
                        + "建议把同类题的「第一步检查项」写成固定清单，做完先自检再动笔计算。",
                "错因 DNA：" + errorType + " " + errorCount + " 次 / "
                        + String.format(Locale.ROOT, "%.1f%%", errorRatio)));
        insights.add(insight(
                "高杠杆突破：先拿回「" + kpName + "」",
                "「" + kpName + "」当前掌握度 " + Math.round(targetMastery * 100) + "%，补通后可解锁 "
                        + downstream + " 个下游考点；优先做 3 道同考点变式微测，再用苏格拉底 1→2 阶复盘前提边界。",
                "杠杆靶点：" + kpName + " 掌握度 " + Math.round(targetMastery * 100) + "%，解锁下游 "
                        + downstream + " 个"));

        Map<String, Object> insight = new LinkedHashMap<>();
        insight.put("insights", insights);
        insight.put("motto", "本周先补「" + kpName + "」，再用变式微测把「" + weakName + "」练成稳定得分点。");
        insight.put("reviewRhythm",
                "每日 20 分钟：10 分钟 FSRS 到期复习 + 10 分钟同考点变式微测；第 3 天与第 7 天各复盘一次画像。");
        insight.put("model", "local_deterministic");
        insight.put("subject", sub == null ? "all" : sub);
        insight.put("archetypeTitle", String.valueOf(archetype.getOrDefault("title", "稳健进阶型")));
        return insight;
    }

    private Map<String, Object> insight(String title, String detail, String evidence) {
        Map<String, Object> item = new LinkedHashMap<>();
        item.put("title", title);
        item.put("detail", detail);
        item.put("evidence", evidence);
        return item;
    }

    private Map<String, Object> classifyArchetype(double concept, double calc, double foundation, double memory,
                                                  double avgMastery, List<Map<String, Object>> targets) {
        String code;
        String title;
        String tagline;
        String advice;
        String topKp = targets.isEmpty() ? "核心薄弱知识点" : String.valueOf(targets.get(0).get("kpName"));

        if (foundation <= Math.min(concept, calc) && foundation < 68) {
            code = "foundation_builder";
            title = "前置根基待夯实型";
            tagline = "高阶题失分往往源自上游先修概念松动，补通根因可撬动整片考点";
            advice = "优先沿先修链回补「" + topKp + "」等高杠杆前置节点，再刷综合压轴变式，投入产出比最高。";
        } else if (concept <= calc && concept < 74) {
            code = "concept_refiner";
            title = "概念辨析攻坚型";
            tagline = "基本运算稳健，但易在定义边界、适用条件与反例情形上混淆";
            advice = "针对「" + topKp + "」使用苏格拉底启发模式逐阶自问前提边界，并将对比卡片同步至 Obsidian 双链复盘。";
        } else if (calc < 74) {
            code = "precision_polisher";
            title = "运算收尾易疏漏型";
            tagline = "解题方向判断准确，但常在化简符号、临界校验与收尾步骤失分";
            advice = "对「" + topKp + "」建立「首步定义域 + 末步回代」双检清单，并通过 3 道变式微测验固化步骤稳定性。";
        } else if (memory < 68) {
            code = "retention_booster";
            title = "抗遗忘节律优化型";
            tagline = "当次理解快，但间隔复习断档导致考前熟练度回落";
            advice = "坚持每日清零 FSRS 复习队列，把错题原子卡导入 Obsidian 配合间隔复习保持长期记忆曲线。";
        } else {
            code = "steady_advancer";
            title = "稳健进阶领跑型";
            tagline = "基础扎实、错因分布收敛，已具备跨知识点迁移攻坚能力";
            advice = "围绕「" + topKp + "」开展高难度变式微测验与跨章节综合串联，冲刺高分天花板。";
        }

        Map<String, Object> map = new LinkedHashMap<>();
        map.put("code", code);
        map.put("title", title);
        map.put("tagline", tagline);
        map.put("advice", advice);
        map.put("readinessIndex", (int) Math.round(avgMastery * 100));
        return map;
    }

    private List<Map<String, Object>> buildSevenDayPlan(List<Map<String, Object>> targets, int dueReviews) {
        List<Map<String, Object>> plan = new ArrayList<>();
        String[] dayLabels = {"Day 1", "Day 2", "Day 3", "Day 4", "Day 5", "Day 6", "Day 7"};
        String[] focuses = {
                "根因溯源 · 先修止血",
                "概念精辨 · 苏格拉底启发",
                "变式微测 · 迁移验证",
                "间隔抗遗忘 · FSRS 清零",
                "次高杠杆 · 专题突破",
                "双链沉淀 · Obsidian 知识复盘",
                "周度闭环 · 模拟自测与画像复查"
        };

        for (int i = 0; i < 7; i++) {
            Map<String, Object> target = targets.isEmpty() ? null : targets.get(i % targets.size());
            String kpName = target == null ? "当前学科高频错题" : String.valueOf(target.get("kpName"));
            int unlocked = target == null ? 0 : ((Number) target.get("downstreamCount")).intValue();
            String action = switch (i) {
                case 0 -> "先回看「" + kpName + "」的先修链图谱" + (unlocked > 0 ? "（补通可解锁 " + unlocked + " 个下游考点）" : "") + "，核对引用原文卡片。";
                case 1 -> "打开「" + kpName + "」错题的苏格拉底启发面板，完成 1→2 阶自主破冰后再核对完整解析。";
                case 2 -> "完成「" + kpName + "」对应 3 道同考点变式微测验并提交自评，实时拉升掌握度快照。";
                case 3 -> "清空今日 FSRS 待复习卡片（当前待复 " + Math.max(dueReviews, 2) + " 题），对模糊点按 Again 缩短复习间隔。";
                case 4 -> "攻坚次高杠杆薄弱点「" + kpName + "」，整理 1 条「第一避坑检查项」写入校对备注。";
                case 5 -> "一键导出本周 Obsidian 双链知识库包，在关系图谱中补写个人思考总结。";
                default -> "上传 1 份新阶段诊断卷触发全链路重测，对照五维认知雷达复查本周掌握度净增幅。";
            };
            Map<String, Object> row = new LinkedHashMap<>();
            row.put("day", dayLabels[i]);
            row.put("focus", focuses[i]);
            row.put("targetKp", kpName);
            row.put("action", action);
            row.put("estMinutes", i == 6 ? 35 : (i == 3 ? 15 : 20));
            plan.add(row);
        }
        return plan;
    }

    private Map<String, Object> dim(String name, double score, String basis) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("name", name);
        m.put("score", (int) Math.round(score));
        m.put("basis", basis);
        return m;
    }

    private double clampScore(double val) {
        return Math.max(25.0, Math.min(98.0, val));
    }

    private double round1(double v) {
        return Math.round(v * 10.0) / 10.0;
    }

    private double round2(double v) {
        return Math.round(v * 100.0) / 100.0;
    }

    private double round3(double v) {
        return Math.round(v * 1000.0) / 1000.0;
    }
}
