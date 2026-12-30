package com.zhiyue.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.zhiyue.common.UserContext;
import com.zhiyue.entity.FileRecord;
import com.zhiyue.entity.KnowledgePoint;
import com.zhiyue.entity.Mastery;
import com.zhiyue.entity.MasterySnapshot;
import com.zhiyue.entity.ParseTask;
import com.zhiyue.entity.Question;
import com.zhiyue.entity.QuestionAnalysis;
import com.zhiyue.entity.QuestionKp;
import com.zhiyue.entity.ReviewItem;
import com.zhiyue.entity.SocraticMessage;
import com.zhiyue.entity.StudyPlanCheckin;
import com.zhiyue.entity.SubjectConfig;
import com.zhiyue.mapper.FileRecordMapper;
import com.zhiyue.mapper.KnowledgePointMapper;
import com.zhiyue.mapper.MasteryMapper;
import com.zhiyue.mapper.MasterySnapshotMapper;
import com.zhiyue.mapper.ParseTaskMapper;
import com.zhiyue.mapper.QuestionAnalysisMapper;
import com.zhiyue.mapper.QuestionKpMapper;
import com.zhiyue.mapper.QuestionMapper;
import com.zhiyue.mapper.ReviewItemMapper;
import com.zhiyue.mapper.SocraticMessageMapper;
import com.zhiyue.mapper.StudyPlanCheckinMapper;
import com.zhiyue.mapper.SubjectConfigMapper;
import org.springframework.stereotype.Service;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.concurrent.ConcurrentHashMap;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * Wave 7 深度学情分析：多份试卷横向成长对比与最近 N 天学习活跃度热力图。
 * 所有带 user_id 的表均依赖 MyBatis-Plus 租户拦截器自动隔离。
 */
@Service
public class GrowthAnalyticsService {

    private static final DateTimeFormatter DATE_TIME = DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm:ss");
    private static final DateTimeFormatter DATE = DateTimeFormatter.ofPattern("yyyy-MM-dd");
    private static final long COMPARISON_TTL_MS = 5 * 60 * 1000L;
    private static final long STATIC_TTL_MS = 10 * 60 * 1000L;
    private static final int MAX_COMPARISON_CACHE = 512;

    private record CachedComparison(Map<String, Object> value, String fingerprint, long expiresAt) {
    }

    private final Map<String, CachedComparison> comparisonCache =
            java.util.Collections.synchronizedMap(new LinkedHashMap<>(64, 0.75f, true) {
                @Override
                protected boolean removeEldestEntry(Map.Entry<String, CachedComparison> eldest) {
                    return size() > MAX_COMPARISON_CACHE;
                }
            });
    private final java.util.Set<String> coachInFlight = java.util.concurrent.ConcurrentHashMap.newKeySet();
    /** 单线程后台刷新 AI 评语：请求线程不再等大模型。 */
    private final java.util.concurrent.ExecutorService coachExecutor =
            java.util.concurrent.Executors.newSingleThreadExecutor(runnable -> {
                Thread thread = new Thread(runnable, "coach-refresh");
                thread.setDaemon(true);
                return thread;
            });
    private volatile Map<String, KnowledgePoint> kpCache;
    private volatile long kpCacheAt;
    private volatile Map<String, String> subjectNameCache;
    private volatile long subjectNameCacheAt;

    /** 只查两个聚合值，代价远低于把全部任务/题目再算一遍。 */
    private String fingerprintOf(String normalized) {
        long tasks = taskMapper.selectCount(new LambdaQueryWrapper<ParseTask>()
                .eq(ParseTask::getStatus, "SUCCEEDED")
                .eq(normalized != null, ParseTask::getSubject, normalized));
        ParseTask lastTask = taskMapper.selectOne(new LambdaQueryWrapper<ParseTask>()
                .select(ParseTask::getId)
                .eq(ParseTask::getStatus, "SUCCEEDED")
                .eq(normalized != null, ParseTask::getSubject, normalized)
                .orderByDesc(ParseTask::getId)
                .last("LIMIT 1"));
        QuestionAnalysis lastAnalysis = analysisMapper.selectOne(new LambdaQueryWrapper<QuestionAnalysis>()
                .select(QuestionAnalysis::getId)
                .orderByDesc(QuestionAnalysis::getId)
                .last("LIMIT 1"));
        MasterySnapshot lastSnapshot = snapshotMapper.selectOne(new LambdaQueryWrapper<MasterySnapshot>()
                .select(MasterySnapshot::getId)
                .orderByDesc(MasterySnapshot::getId)
                .last("LIMIT 1"));
        Question lastReviewed = questionMapper.selectOne(new LambdaQueryWrapper<Question>()
                .select(Question::getReviewedAt)
                .isNotNull(Question::getReviewedAt)
                .orderByDesc(Question::getReviewedAt)
                .last("LIMIT 1"));
        return tasks + ":" + (lastTask == null ? 0 : lastTask.getId()) + ":"
                + (lastAnalysis == null ? 0 : lastAnalysis.getId()) + ":"
                + (lastSnapshot == null ? 0 : lastSnapshot.getId()) + ":"
                + (lastReviewed == null || lastReviewed.getReviewedAt() == null ? 0 : lastReviewed.getReviewedAt());
    }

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
    private final MasteryMapper masteryMapper;
    private final MasterySnapshotMapper snapshotMapper;
    private final ReviewItemMapper reviewMapper;
    private final StudyPlanCheckinMapper checkinMapper;
    private final SocraticMessageMapper socraticMapper;
    private final KnowledgePointMapper kpMapper;
    private final SubjectConfigMapper subjectConfigMapper;
    private final FileRecordMapper fileRecordMapper;
    private final AiClient aiClient;

    public GrowthAnalyticsService(ParseTaskMapper taskMapper,
                                  QuestionMapper questionMapper,
                                  QuestionKpMapper questionKpMapper,
                                  QuestionAnalysisMapper analysisMapper,
                                  MasteryMapper masteryMapper,
                                  MasterySnapshotMapper snapshotMapper,
                                  ReviewItemMapper reviewMapper,
                                  StudyPlanCheckinMapper checkinMapper,
                                  SocraticMessageMapper socraticMapper,
                                  KnowledgePointMapper kpMapper,
                                  SubjectConfigMapper subjectConfigMapper,
                                  FileRecordMapper fileRecordMapper,
                                  AiClient aiClient) {
        this.taskMapper = taskMapper;
        this.questionMapper = questionMapper;
        this.questionKpMapper = questionKpMapper;
        this.analysisMapper = analysisMapper;
        this.masteryMapper = masteryMapper;
        this.snapshotMapper = snapshotMapper;
        this.reviewMapper = reviewMapper;
        this.checkinMapper = checkinMapper;
        this.socraticMapper = socraticMapper;
        this.kpMapper = kpMapper;
        this.subjectConfigMapper = subjectConfigMapper;
        this.fileRecordMapper = fileRecordMapper;
        this.aiClient = aiClient;
    }

    /** 同一份数据不要重复算 8 秒：按「用户 + 学科 + 数据指纹」缓存，任务或归因一变就失效。 */
    public Map<String, Object> examComparison(String subject) {
        String normalized = normalizeSubject(subject);
        String key = String.valueOf(UserContext.getUserId()) + "|" + (normalized == null ? "*" : normalized);
        String fingerprint = fingerprintOf(normalized);
        long now = System.currentTimeMillis();
        CachedComparison cached = comparisonCache.get(key);
        if (cached != null && cached.fingerprint().equals(fingerprint) && cached.expiresAt() > now) {
            if (Boolean.TRUE.equals(cached.value().get("coachPending"))) {
                // 上次后台刷新可能失败或进程刚重启，命中缓存时再补一次
                scheduleCoachRefresh(key, normalized, fingerprint, UserContext.getUserId());
            }
            return cached.value();
        }
        Long userId = UserContext.getUserId();
        Map<String, Object> result = computeExamComparison(normalized, false);
        result.put("coachPending", true);
        comparisonCache.put(key, new CachedComparison(result, fingerprint, now + COMPARISON_TTL_MS));
        scheduleCoachRefresh(key, normalized, fingerprint, userId);
        return result;
    }

    /** 后台补一次 AI 评语；同一 key 同时只跑一个，跑完替换缓存，下次请求即可看到。 */
    private void scheduleCoachRefresh(String key, String normalized, String fingerprint, Long userId) {
        if (userId == null || !coachInFlight.add(key)) {
            return;
        }
        coachExecutor.submit(() -> {
            try {
                UserContext.set(userId, "system");
                if (!fingerprint.equals(fingerprintOf(normalized))) {
                    return;
                }
                Map<String, Object> fresh = computeExamComparison(normalized, true);
                fresh.put("coachPending", false);
                comparisonCache.put(key, new CachedComparison(
                        fresh, fingerprint, System.currentTimeMillis() + COMPARISON_TTL_MS));
            } catch (Exception ignored) {
                // AI 评语失败时保留确定性结果
            } finally {
                coachInFlight.remove(key);
                UserContext.clear();
            }
        });
    }

    private Map<String, Object> computeExamComparison(String normalized, boolean includeAi) {
        Map<String, String> subjectNames = subjectNames();
        Map<String, KnowledgePoint> kpByCode = kpByCode();
        Map<String, Double> masteryByKp = masteryByKp();

        List<ParseTask> tasks = taskMapper.selectList(new LambdaQueryWrapper<ParseTask>()
                .eq(normalized != null, ParseTask::getSubject, normalized)
                .eq(ParseTask::getStatus, "SUCCEEDED")
                .orderByAsc(ParseTask::getCreatedAt)
                .orderByAsc(ParseTask::getId));
        if (tasks.isEmpty()) {
            return emptyComparison(normalized);
        }

        List<Long> taskIds = tasks.stream().map(ParseTask::getId).toList();
        List<Question> questions = questionMapper.selectList(new LambdaQueryWrapper<Question>()
                .in(Question::getTaskId, taskIds)
                .orderByAsc(Question::getId));
        Map<Long, List<Question>> questionsByTask = new HashMap<>();
        for (Question question : questions) {
            questionsByTask.computeIfAbsent(question.getTaskId(), key -> new ArrayList<>()).add(question);
        }

        Map<Long, List<QuestionKp>> kpByQuestion = new HashMap<>();
        if (!questions.isEmpty()) {
            List<Long> questionIds = questions.stream().map(Question::getId).toList();
            for (QuestionKp mapping : questionKpMapper.selectList(new LambdaQueryWrapper<QuestionKp>()
                    .in(QuestionKp::getQuestionId, questionIds))) {
                kpByQuestion.computeIfAbsent(mapping.getQuestionId(), key -> new ArrayList<>()).add(mapping);
            }
        }

        Map<Long, QuestionAnalysis> analysisByQuestion = new HashMap<>();
        for (QuestionAnalysis analysis : analysisMapper.selectList(new LambdaQueryWrapper<QuestionAnalysis>()
                .in(QuestionAnalysis::getTaskId, taskIds))) {
            analysisByQuestion.putIfAbsent(analysis.getQuestionId(), analysis);
        }

        Map<String, List<MasterySnapshot>> snapshotsByKp = new HashMap<>();
        Map<Long, Map<String, Double>> taskSnapshotMastery = new HashMap<>();
        for (MasterySnapshot snapshot : snapshotMapper.selectList(new LambdaQueryWrapper<MasterySnapshot>()
                .in(MasterySnapshot::getTaskId, taskIds))) {
            if (snapshot.getKpCode() != null) {
                snapshotsByKp.computeIfAbsent(snapshot.getKpCode(), key -> new ArrayList<>()).add(snapshot);
                taskSnapshotMastery.computeIfAbsent(snapshot.getTaskId(), key -> new HashMap<>())
                        .putIfAbsent(snapshot.getKpCode(),
                                snapshotValue(snapshot, masteryByKp.getOrDefault(snapshot.getKpCode(), 0.5)));
            }
        }
        for (List<MasterySnapshot> snapshots : snapshotsByKp.values()) {
            snapshots.sort(Comparator.comparing(MasterySnapshot::getCreatedAt,
                    Comparator.nullsLast(Comparator.naturalOrder())));
        }

        List<Map<String, Object>> exams = new ArrayList<>();
        Map<String, Integer> wrongAppearances = new LinkedHashMap<>();
        Set<String> historicalWrongKps = new LinkedHashSet<>();
        Double previousMastery = null;
        double firstAccuracy = 0.0;
        double lastAccuracy = 0.0;
        double firstAvgMastery = 0.0;
        double lastAvgMastery = 0.0;
        Map<String, Object> bestExam = null;
        double bestAccuracy = -1.0;

        for (ParseTask task : tasks) {
            List<Question> taskQuestions = questionsByTask.getOrDefault(task.getId(), List.of());
            List<Question> wrongQuestions = taskQuestions.stream()
                    .filter(question -> isWrong(question.getMarkType()))
                    .toList();
            int questionCount = taskQuestions.size();
            int wrongCount = wrongQuestions.size();
            // 只统计真正批改过的题（correct/half/wrong）；none 表示没红笔、未批改，不计入正确率
            List<Question> gradedQuestions = taskQuestions.stream()
                    .filter(question -> question.getMarkType() != null
                            && !"none".equals(question.getMarkType()))
                    .toList();
            int gradedCount = gradedQuestions.size();
            long correctCount = gradedQuestions.stream()
                    .filter(question -> "correct".equals(question.getMarkType())).count();
            long halfCount = gradedQuestions.stream()
                    .filter(question -> "half".equals(question.getMarkType())).count();
            double accuracy = gradedCount == 0 ? 0.0
                    : round1((correctCount + 0.5 * halfCount) * 100.0 / gradedCount);

            Set<String> examKpCodes = new LinkedHashSet<>();
            for (Question question : taskQuestions) {
                for (QuestionKp mapping : kpByQuestion.getOrDefault(question.getId(), List.of())) {
                    if (mapping.getKpCode() != null && !mapping.getKpCode().isBlank()) {
                        examKpCodes.add(mapping.getKpCode());
                    }
                }
            }
            double avgMastery = averageMastery(examKpCodes,
                    taskSnapshotMastery.getOrDefault(task.getId(), Map.of()), masteryByKp);

            Map<String, Integer> errorTypeCounts = new LinkedHashMap<>();
            Map<String, Double> weakKpMastery = new LinkedHashMap<>();
            for (Question question : wrongQuestions) {
                QuestionAnalysis analysis = analysisByQuestion.get(question.getId());
                String errorType = analysis == null || analysis.getErrorType() == null
                        || analysis.getErrorType().isBlank() ? "未归因" : analysis.getErrorType();
                errorTypeCounts.merge(errorType, 1, Integer::sum);
                for (QuestionKp mapping : kpByQuestion.getOrDefault(question.getId(), List.of())) {
                    if (mapping.getKpCode() == null || mapping.getKpCode().isBlank()) {
                        continue;
                    }
                    historicalWrongKps.add(mapping.getKpCode());
                    wrongAppearances.merge(mapping.getKpCode(), 1, Integer::sum);
                    weakKpMastery.putIfAbsent(mapping.getKpCode(),
                            round3(masteryByKp.getOrDefault(mapping.getKpCode(), 0.5)));
                }
            }

            List<Map<String, Object>> weakKps = weakKpMastery.entrySet().stream()
                    .sorted(Map.Entry.comparingByValue())
                    .limit(3)
                    .map(entry -> {
                        Map<String, Object> view = new LinkedHashMap<>();
                        view.put("kpCode", entry.getKey());
                        view.put("kpName", kpName(kpByCode, entry.getKey()));
                        view.put("mastery", entry.getValue());
                        return view;
                    })
                    .toList();

            double delta = previousMastery == null ? 0.0 : round3(avgMastery - previousMastery);
            previousMastery = avgMastery;

            Map<String, Object> exam = new LinkedHashMap<>();
            exam.put("taskId", task.getId());
            exam.put("taskNo", task.getTaskNo());
            exam.put("title", titleOf(task));
            exam.put("subject", task.getSubject());
            exam.put("subjectName", subjectNames.getOrDefault(task.getSubject(), task.getSubject()));
            exam.put("createdAt", task.getCreatedAt() == null ? "" : task.getCreatedAt().format(DATE_TIME));
            exam.put("questionCount", questionCount);
            exam.put("wrongCount", wrongCount);
            exam.put("gradedCount", gradedCount);
            exam.put("ungradedCount", questionCount - gradedCount);
            exam.put("accuracyRate", accuracy);
            exam.put("avgMastery", round3(avgMastery));
            exam.put("masteryDeltaFromPrev", delta);
            exam.put("errorTypeCounts", errorTypeCounts);
            exam.put("weakKps", weakKps);
            exams.add(exam);

            if (exams.size() == 1) {
                firstAccuracy = accuracy;
                firstAvgMastery = avgMastery;
            }
            lastAccuracy = accuracy;
            lastAvgMastery = avgMastery;
            if (accuracy > bestAccuracy) {
                bestAccuracy = accuracy;
                bestExam = exam;
            }
        }

        List<Map<String, Object>> conqueredKps = conqueredKps(
                historicalWrongKps, snapshotsByKp, masteryByKp, kpByCode);
        List<Map<String, Object>> recurringWeakKps = recurringWeakKps(
                wrongAppearances, snapshotsByKp, masteryByKp, kpByCode);

        Map<String, Object> summary = new LinkedHashMap<>();
        summary.put("accuracyDelta", round1(lastAccuracy - firstAccuracy));
        summary.put("avgMasteryDelta", round3(lastAvgMastery - firstAvgMastery));
        summary.put("conqueredCount", conqueredKps.size());
        summary.put("recurringWeakCount", recurringWeakKps.size());
        summary.put("growthVelocity", tasks.size() <= 1 ? 0.0
                : round3((lastAvgMastery - firstAvgMastery) / (tasks.size() - 1)));
        summary.put("bestExamTitle", bestExam == null ? "" : bestExam.get("title"));
        summary.put("focusRecommendation", recommendation(recurringWeakKps, conqueredKps));

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("subject", normalized == null ? "all" : normalized);
        result.put("examCount", exams.size());
        result.put("exams", exams);
        result.put("conqueredKps", conqueredKps);
        result.put("recurringWeakKps", recurringWeakKps);
        result.put("summary", summary);
        result.put("coachReport", coachReport(result, includeAi));
        return result;
    }

    public Map<String, Object> studyHeatmap(int days) {
        return studyHeatmap(days, null);
    }

    public Map<String, Object> studyHeatmap(int days, String subject) {
        int window = Math.min(365, Math.max(7, days));
        String normalized = normalizeSubject(subject);
        LocalDate end = LocalDate.now();
        LocalDate start = end.minusDays(window - 1L);
        LocalDateTime startAt = start.atStartOfDay();
        LocalDateTime endAt = end.plusDays(1).atStartOfDay();

        Map<LocalDate, int[]> counts = new LinkedHashMap<>();
        for (int index = 0; index < window; index++) {
            counts.put(start.plusDays(index), new int[5]);
        }

        // 若指定了单学科，预加载该学科的题目 ID 集合与知识点映射，确保五类事件均按学科隔离
        Set<Long> subjectQuestionIds = null;
        Map<String, KnowledgePoint> kpMap = null;
        if (normalized != null) {
            kpMap = kpByCode();
            List<ParseTask> subjectTasks = taskMapper.selectList(new LambdaQueryWrapper<ParseTask>()
                    .select(ParseTask::getId)
                    .eq(ParseTask::getSubject, normalized));
            subjectQuestionIds = new java.util.HashSet<>();
            if (!subjectTasks.isEmpty()) {
                List<Long> subjectTaskIds = subjectTasks.stream().map(ParseTask::getId).toList();
                for (Question q : questionMapper.selectList(new LambdaQueryWrapper<Question>()
                        .select(Question::getId)
                        .in(Question::getTaskId, subjectTaskIds))) {
                    if (q.getId() != null) {
                        subjectQuestionIds.add(q.getId());
                    }
                }
            }
        }

        for (ParseTask task : taskMapper.selectList(new LambdaQueryWrapper<ParseTask>()
                .eq(normalized != null, ParseTask::getSubject, normalized)
                .ge(ParseTask::getCreatedAt, startAt)
                .lt(ParseTask::getCreatedAt, endAt))) {
            addEvent(counts, task.getCreatedAt(), 0);
        }
        if (subjectQuestionIds == null || !subjectQuestionIds.isEmpty()) {
            for (ReviewItem review : reviewMapper.selectList(new LambdaQueryWrapper<ReviewItem>()
                    .ge(ReviewItem::getLastReview, startAt)
                    .lt(ReviewItem::getLastReview, endAt))) {
                if (subjectQuestionIds == null || subjectQuestionIds.contains(review.getQuestionId())) {
                    addEvent(counts, review.getLastReview(), 1);
                }
            }
        }
        for (MasterySnapshot snapshot : snapshotMapper.selectList(new LambdaQueryWrapper<MasterySnapshot>()
                .ge(MasterySnapshot::getCreatedAt, startAt)
                .lt(MasterySnapshot::getCreatedAt, endAt))) {
            if (normalized != null) {
                KnowledgePoint kp = kpMap.get(snapshot.getKpCode());
                if (kp == null || !normalized.equals(kp.getSubject())) {
                    continue;
                }
            }
            addEvent(counts, snapshot.getCreatedAt(), 2);
        }
        for (StudyPlanCheckin checkin : checkinMapper.selectList(new LambdaQueryWrapper<StudyPlanCheckin>()
                .eq(StudyPlanCheckin::getChecked, 1)
                .eq(normalized != null, StudyPlanCheckin::getSubject, normalized)
                .ge(StudyPlanCheckin::getUpdatedAt, startAt)
                .lt(StudyPlanCheckin::getUpdatedAt, endAt))) {
            addEvent(counts, checkin.getUpdatedAt(), 3);
        }
        if (subjectQuestionIds == null || !subjectQuestionIds.isEmpty()) {
            for (SocraticMessage message : socraticMapper.selectList(new LambdaQueryWrapper<SocraticMessage>()
                    .ge(SocraticMessage::getCreatedAt, startAt)
                    .lt(SocraticMessage::getCreatedAt, endAt))) {
                if (subjectQuestionIds == null || subjectQuestionIds.contains(message.getQuestionId())) {
                    addEvent(counts, message.getCreatedAt(), 4);
                }
            }
        }

        List<Map<String, Object>> cells = new ArrayList<>();
        int totalEvents = 0;
        int activeDays = 0;
        int longestStreak = 0;
        int runningStreak = 0;
        for (Map.Entry<LocalDate, int[]> entry : counts.entrySet()) {
            int[] values = entry.getValue();
            int count = values[0] + values[1] + values[2] + values[3] + values[4];
            totalEvents += count;
            if (count > 0) {
                activeDays++;
                runningStreak++;
                longestStreak = Math.max(longestStreak, runningStreak);
            } else {
                runningStreak = 0;
            }

            Map<String, Object> breakdown = new LinkedHashMap<>();
            breakdown.put("tasks", values[0]);
            breakdown.put("reviews", values[1]);
            breakdown.put("snapshots", values[2]);
            breakdown.put("checkins", values[3]);
            breakdown.put("socratic", values[4]);

            Map<String, Object> cell = new LinkedHashMap<>();
            cell.put("date", entry.getKey().format(DATE));
            cell.put("count", count);
            cell.put("level", level(count));
            cell.put("breakdown", breakdown);
            cells.add(cell);
        }

        int currentStreak = 0;
        for (int index = cells.size() - 1; index >= 0; index--) {
            if (((Number) cells.get(index).get("count")).intValue() > 0) {
                currentStreak++;
            } else {
                break;
            }
        }

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("days", window);
        result.put("totalEvents", totalEvents);
        result.put("activeDays", activeDays);
        result.put("currentStreak", currentStreak);
        result.put("longestStreak", longestStreak);
        result.put("cells", cells);
        return result;
    }

    private Map<String, Object> emptyComparison(String normalized) {
        Map<String, Object> summary = new LinkedHashMap<>();
        summary.put("accuracyDelta", 0.0);
        summary.put("avgMasteryDelta", 0.0);
        summary.put("conqueredCount", 0);
        summary.put("recurringWeakCount", 0);
        summary.put("growthVelocity", 0.0);
        summary.put("bestExamTitle", "");
        summary.put("focusRecommendation", "先完成一份完整试卷，建立成长对比基线。");

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("subject", normalized == null ? "all" : normalized);
        result.put("examCount", 0);
        result.put("exams", List.of());
        result.put("conqueredKps", List.of());
        result.put("recurringWeakKps", List.of());
        result.put("summary", summary);
        result.put("coachReport", coachReport(result, false));
        return result;
    }

    private Map<String, Object> coachReport(Map<String, Object> result, boolean includeAi) {
        Map<String, Object> fallback = deterministicCoach(result);
        if (!includeAi) {
            return fallback;
        }
        List<Map<String, Object>> exams = listOfMaps(result.get("exams"));
        if (exams.isEmpty()) {
            return fallback;
        }
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("subject", result.get("subject"));
        payload.put("examCount", exams.size());
        payload.put("exams", result.get("exams"));
        payload.put("conqueredKps", result.get("conqueredKps"));
        payload.put("recurringWeakKps", result.get("recurringWeakKps"));
        payload.put("summary", result.get("summary"));
        Map<String, Object> ai = null;
        try {
            ai = aiClient.growthReport(payload, "growth-analytics");
        } catch (Exception ignored) {
            // AI 不可用时使用 Java 确定性策略
        }
        return normalizeCoach(ai, fallback, exams.size());
    }

    private static final java.util.regex.Pattern INTERNAL_CODE_RE = java.util.regex.Pattern.compile(
            "\\s*[（(]?\\s*(?:cnm_[a-zA-Z0-9_-]+|(?:HS|MS|PS|CS|KP|PHY|CHEM|BIO|ENG|CHI|HIST|GEO|POL|MATH|COLLEGE|LINEAR|DISCRETE|PROBABILITY|DATABASE|SOFTWARE|DIGITAL|ANALOG|PROGRAMMING)[A-Z0-9_]*-[A-Z0-9_-]{2,})\\s*[）)]?");

    private static String sanitizeCoachText(String raw) {
        if (raw == null || raw.isBlank()) {
            return "";
        }
        String cleaned = INTERNAL_CODE_RE.matcher(raw).replaceAll("");
        cleaned = cleaned
                .replaceAll("[（(]\\s*[,，、;；\\s]*[）)]", "")
                .replaceAll("[,，、]{2,}", "、")
                .replaceAll("\\s{2,}", " ")
                .trim();
        return cleaned;
    }

    private static String alignHeadlineExamCount(String headline, int examCount) {
        if (headline == null || headline.isBlank() || examCount <= 0) {
            return headline == null ? "" : headline;
        }
        return headline.replaceFirst("(?<![0-9.])\\d+(?=\\s*[份套张次]?(?:跨学科|归档|模拟|阶段)?(?:试卷|考卷|卷))",
                String.valueOf(examCount));
    }

    private Map<String, Object> normalizeCoach(Map<String, Object> ai, Map<String, Object> fallback, int examCount) {
        if (ai == null) {
            return fallback;
        }
        String headline = alignHeadlineExamCount(sanitizeCoachText(asString(ai.get("headline"))), examCount);
        List<String> highlights = asStringList(ai.get("conqueredHighlights")).stream()
                .map(GrowthAnalyticsService::sanitizeCoachText).filter(s -> !s.isBlank()).toList();
        List<String> risks = asStringList(ai.get("persistentRisks")).stream()
                .map(GrowthAnalyticsService::sanitizeCoachText).filter(s -> !s.isBlank()).toList();
        List<String> checklist = asStringList(ai.get("examDayChecklist")).stream()
                .map(GrowthAnalyticsService::sanitizeCoachText).filter(s -> !s.isBlank()).toList();
        String predicted = sanitizeCoachText(asString(ai.get("predictedGainRange")));
        if (headline.isBlank() || highlights.isEmpty() || risks.isEmpty()
                || checklist.isEmpty() || predicted.isBlank()) {
            return fallback;
        }
        Map<String, Object> coach = new LinkedHashMap<>();
        coach.put("headline", headline);
        coach.put("conqueredHighlights", highlights.subList(0, Math.min(3, highlights.size())));
        coach.put("persistentRisks", risks.subList(0, Math.min(3, risks.size())));
        coach.put("examDayChecklist", checklist.subList(0, Math.min(4, checklist.size())));
        coach.put("predictedGainRange", predicted);
        coach.put("model", asString(ai.get("model"), "ai"));
        return coach;
    }

    private Map<String, Object> deterministicCoach(Map<String, Object> result) {
        List<Map<String, Object>> exams = listOfMaps(result.get("exams"));
        List<Map<String, Object>> conquered = listOfMaps(result.get("conqueredKps"));
        List<Map<String, Object>> recurring = listOfMaps(result.get("recurringWeakKps"));
        Map<String, Object> summary = result.get("summary") instanceof Map<?, ?> map
                ? castMap(map) : Map.of();

        if (exams.isEmpty()) {
            Map<String, Object> empty = new LinkedHashMap<>();
            empty.put("headline", "暂无已解析试卷，先完成一份完整试卷建立成长基线。");
            empty.put("conqueredHighlights", List.of("完成首份试卷后，这里会展示跨卷掌握度回升的考点。"));
            empty.put("persistentRisks", List.of("暂未暴露顽固盲点，先建立第一份错题画像。"));
            empty.put("examDayChecklist", List.of(
                    "先完成一份完整试卷，确保题目、批改与归因全部落库。",
                    "开考先写「定义域 / 适用条件 / 符号」三查清单。",
                    "交卷前 5 分钟回看最不确定的两道题。"));
            empty.put("predictedGainRange", "先建立基线，再按首卷错因给出提分区间。");
            empty.put("model", "deterministic_rule");
            return empty;
        }

        double firstAccuracy = asDouble(exams.get(0).get("accuracyRate"));
        double lastAccuracy = asDouble(exams.get(exams.size() - 1).get("accuracyRate"));
        double accuracyDelta = asDouble(summary.get("accuracyDelta"), lastAccuracy - firstAccuracy);
        int conqueredCount = summary.containsKey("conqueredCount")
                ? asInt(summary.get("conqueredCount")) : conquered.size();
        int recurringCount = summary.containsKey("recurringWeakCount")
                ? asInt(summary.get("recurringWeakCount")) : recurring.size();

        String headline = String.format(
                "%d 份试卷横向对比：正确率 %.1f%% → %.1f%%，已攻克 %d 个考点，仍有 %d 个顽固盲点需要考前守住。",
                exams.size(), firstAccuracy, lastAccuracy, conqueredCount, recurringCount);

        List<String> highlights = new ArrayList<>();
        for (Map<String, Object> item : conquered) {
            String name = asString(item.get("kpName"), asString(item.get("kpCode"), "未命名考点"));
            double first = asDouble(item.get("firstMastery"));
            double latest = asDouble(item.get("latestMastery"));
            double gain = asDouble(item.get("gain"), latest - first);
            highlights.add(String.format("%s：掌握度 %.0f%% → %.0f%%（%+.0f%%）",
                    name, first * 100, latest * 100, gain * 100));
            if (highlights.size() == 3) {
                break;
            }
        }
        if (highlights.isEmpty()) {
            highlights.add(String.format("跨卷正确率变化 %+.1f 个百分点，继续保持每日复盘。", accuracyDelta));
        }

        List<String> risks = new ArrayList<>();
        for (Map<String, Object> item : recurring) {
            String name = asString(item.get("kpName"), asString(item.get("kpCode"), "未命名考点"));
            int appearances = asInt(item.get("appearances"));
            double latest = asDouble(item.get("latestMastery"));
            risks.add(String.format("%s：累计错 %d 次，最新掌握度 %.0f%%，考前优先做 3 道变式并复述解题第一步。",
                    name, appearances, latest * 100));
            if (risks.size() == 3) {
                break;
            }
        }
        if (risks.isEmpty()) {
            risks.add("暂未发现跨卷反复暴露的盲点，保持每日 FSRS 复习与错题回看节奏。");
        }

        String focusName = recurring.isEmpty()
                ? (conquered.isEmpty() ? "最薄弱考点" : asString(conquered.get(0).get("kpName"), "最薄弱考点"))
                : asString(recurring.get(0).get("kpName"), "最薄弱考点");
        List<String> checklist = List.of(
                "考前 10 分钟：完成「" + focusName + "」3 道变式热身，重点复述第一步。",
                "开考先写「定义域 / 适用条件 / 符号」三查清单，避免重复错因。",
                "遇到「" + focusName + "」先停 10 秒，口述解题路径再动笔。",
                "交卷前 5 分钟回看已攻克考点的边界与符号。");

        double avgDelta = asDouble(summary.get("avgMasteryDelta"));
        String predicted;
        if (avgDelta > 0) {
            int low = Math.max(2, Math.min(15, (int) Math.round(Math.abs(avgDelta) * 100 * 0.5)));
            predicted = String.format("按当前成长斜率，考前可再提 %d–%d 分。", low, low + 3);
        } else {
            predicted = "先稳住当前水平，考前目标再提 2–5 分。";
        }

        Map<String, Object> coach = new LinkedHashMap<>();
        coach.put("headline", headline);
        coach.put("conqueredHighlights", highlights);
        coach.put("persistentRisks", risks);
        coach.put("examDayChecklist", checklist);
        coach.put("predictedGainRange", predicted);
        coach.put("model", "deterministic_rule");
        return coach;
    }

    @SuppressWarnings("unchecked")
    private static List<Map<String, Object>> listOfMaps(Object value) {
        if (!(value instanceof List<?> list)) {
            return List.of();
        }
        List<Map<String, Object>> out = new ArrayList<>();
        for (Object item : list) {
            if (item instanceof Map<?, ?> map) {
                out.add(castMap(map));
            }
        }
        return out;
    }

    @SuppressWarnings("unchecked")
    private static Map<String, Object> castMap(Map<?, ?> map) {
        return (Map<String, Object>) map;
    }

    private static List<String> asStringList(Object value) {
        if (!(value instanceof List<?> list)) {
            return List.of();
        }
        List<String> out = new ArrayList<>();
        for (Object item : list) {
            if (item != null && !String.valueOf(item).isBlank()) {
                out.add(String.valueOf(item));
            }
        }
        return out;
    }

    private static String asString(Object value) {
        return value == null ? "" : String.valueOf(value).trim();
    }

    private static String asString(Object value, String fallback) {
        String text = asString(value);
        return text.isBlank() ? fallback : text;
    }

    private static double asDouble(Object value) {
        return asDouble(value, 0.0);
    }

    private static double asDouble(Object value, double fallback) {
        if (value instanceof Number number) {
            return number.doubleValue();
        }
        try {
            return Double.parseDouble(String.valueOf(value));
        } catch (NumberFormatException ex) {
            return fallback;
        }
    }

    private static int asInt(Object value) {
        return (int) Math.round(asDouble(value));
    }

    private List<Map<String, Object>> conqueredKps(Set<String> historicalWrongKps,
                                                   Map<String, List<MasterySnapshot>> snapshotsByKp,
                                                   Map<String, Double> masteryByKp,
                                                   Map<String, KnowledgePoint> kpByCode) {
        List<Map<String, Object>> conquered = new ArrayList<>();
        for (String kpCode : historicalWrongKps) {
            double current = masteryByKp.getOrDefault(kpCode, 0.5);
            double first = current;
            double latest = current;
            List<MasterySnapshot> snapshots = snapshotsByKp.getOrDefault(kpCode, List.of());
            if (!snapshots.isEmpty()) {
                first = snapshotValue(snapshots.get(0), current);
                latest = snapshotValue(snapshots.get(snapshots.size() - 1), current);
            }
            double gain = latest - first;
            if (gain >= 0.08 || latest >= 0.72) {
                Map<String, Object> view = new LinkedHashMap<>();
                view.put("kpCode", kpCode);
                view.put("kpName", kpName(kpByCode, kpCode));
                view.put("firstMastery", round3(first));
                view.put("latestMastery", round3(latest));
                view.put("gain", round3(gain));
                conquered.add(view);
            }
        }
        conquered.sort(Comparator.comparingDouble(
                (Map<String, Object> item) -> ((Number) item.get("gain")).doubleValue()).reversed());
        return conquered;
    }

    private List<Map<String, Object>> recurringWeakKps(Map<String, Integer> wrongAppearances,
                                                       Map<String, List<MasterySnapshot>> snapshotsByKp,
                                                       Map<String, Double> masteryByKp,
                                                       Map<String, KnowledgePoint> kpByCode) {
        List<Map<String, Object>> recurring = new ArrayList<>();
        for (Map.Entry<String, Integer> entry : wrongAppearances.entrySet()) {
            if (entry.getValue() < 2) {
                continue;
            }
            String kpCode = entry.getKey();
            double latest = masteryByKp.getOrDefault(kpCode, 0.5);
            List<MasterySnapshot> snapshots = snapshotsByKp.getOrDefault(kpCode, List.of());
            if (!snapshots.isEmpty()) {
                latest = snapshotValue(snapshots.get(snapshots.size() - 1), latest);
            }
            if (latest >= 0.72) {
                continue;
            }
            Map<String, Object> view = new LinkedHashMap<>();
            view.put("kpCode", kpCode);
            view.put("kpName", kpName(kpByCode, kpCode));
            view.put("appearances", entry.getValue());
            view.put("latestMastery", round3(latest));
            recurring.add(view);
        }
        recurring.sort(Comparator
                .comparingInt((Map<String, Object> item) -> ((Number) item.get("appearances")).intValue())
                .reversed()
                .thenComparingDouble(item -> ((Number) item.get("latestMastery")).doubleValue()));
        return recurring;
    }

    private String recommendation(List<Map<String, Object>> recurringWeakKps,
                                  List<Map<String, Object>> conqueredKps) {
        if (!recurringWeakKps.isEmpty()) {
            String names = recurringWeakKps.stream().limit(2)
                    .map(item -> String.valueOf(item.get("kpName")))
                    .reduce((left, right) -> left + "、" + right).orElse("");
            return "优先攻克 " + names + "，建议用变式题 + FSRS 间隔复习连续巩固。";
        }
        if (!conqueredKps.isEmpty()) {
            return "已攻克 " + conqueredKps.size() + " 个考点，继续用多卷对比巩固并保持每日节奏。";
        }
        return "保持每日学习节奏，先完成一份完整试卷建立基线。";
    }

    private Map<String, String> subjectNames() {
        long now = System.currentTimeMillis();
        Map<String, String> cached = subjectNameCache;
        if (cached != null && now - subjectNameCacheAt < STATIC_TTL_MS) {
            return cached;
        }
        Map<String, String> names = new HashMap<>(DEFAULT_SUBJECT_NAMES);
        for (SubjectConfig config : subjectConfigMapper.selectList(null)) {
            if (config.getSubjectCode() != null && config.getSubjectName() != null) {
                names.put(config.getSubjectCode(), config.getSubjectName());
            }
        }
        subjectNameCache = names;
        subjectNameCacheAt = now;
        return names;
    }

    private Map<String, KnowledgePoint> kpByCode() {
        long now = System.currentTimeMillis();
        Map<String, KnowledgePoint> cached = kpCache;
        if (cached != null && now - kpCacheAt < STATIC_TTL_MS) {
            return cached;
        }
        Map<String, KnowledgePoint> points = new HashMap<>();
        for (KnowledgePoint point : kpMapper.selectList(null)) {
            if (point.getCode() != null) {
                points.put(point.getCode(), point);
            }
        }
        kpCache = points;
        kpCacheAt = now;
        return points;
    }

    private Map<String, Double> masteryByKp() {
        Map<String, Double> mastery = new HashMap<>();
        for (Mastery item : masteryMapper.selectList(null)) {
            if (item.getKpCode() != null) {
                mastery.put(item.getKpCode(),
                        item.getScore() == null ? 0.5 : item.getScore().doubleValue());
            }
        }
        return mastery;
    }

    private String titleOf(ParseTask task) {
        if (task.getFileId() != null) {
            FileRecord file = fileRecordMapper.selectById(task.getFileId());
            if (file != null && file.getOriginalName() != null && !file.getOriginalName().isBlank()) {
                return file.getOriginalName();
            }
        }
        return task.getTaskNo() == null || task.getTaskNo().isBlank()
                ? "试卷-" + task.getId() : task.getTaskNo();
    }

    private static double averageMastery(Set<String> kpCodes,
                                         Map<String, Double> taskMastery,
                                         Map<String, Double> currentMastery) {
        if (kpCodes.isEmpty()) {
            return 0.5;
        }
        double total = 0.0;
        for (String kpCode : kpCodes) {
            total += taskMastery.containsKey(kpCode)
                    ? taskMastery.get(kpCode) : currentMastery.getOrDefault(kpCode, 0.5);
        }
        return total / kpCodes.size();
    }

    private static double snapshotValue(MasterySnapshot snapshot, double fallback) {
        if (snapshot.getMasteryAfter() != null) {
            return snapshot.getMasteryAfter().doubleValue();
        }
        if (snapshot.getMasteryBefore() != null) {
            return snapshot.getMasteryBefore().doubleValue();
        }
        return fallback;
    }

    private static void addEvent(Map<LocalDate, int[]> counts, LocalDateTime time, int slot) {
        if (time == null) {
            return;
        }
        int[] values = counts.get(time.toLocalDate());
        if (values != null) {
            values[slot]++;
        }
    }

    private static int level(int count) {
        if (count <= 0) {
            return 0;
        }
        if (count <= 2) {
            return 1;
        }
        if (count <= 5) {
            return 2;
        }
        if (count <= 9) {
            return 3;
        }
        return 4;
    }

    private static boolean isWrong(String markType) {
        return "wrong".equals(markType) || "half".equals(markType);
    }

    private static String kpName(Map<String, KnowledgePoint> kpByCode, String kpCode) {
        KnowledgePoint point = kpByCode.get(kpCode);
        return point == null || point.getName() == null || point.getName().isBlank()
                ? kpCode : point.getName();
    }

    private static String normalizeSubject(String subject) {
        if (subject == null || subject.isBlank() || "all".equalsIgnoreCase(subject)) {
            return null;
        }
        return subject.trim();
    }

    private static double round1(double value) {
        return Math.round(value * 10.0) / 10.0;
    }

    private static double round3(double value) {
        return Math.round(value * 1000.0) / 1000.0;
    }
}
