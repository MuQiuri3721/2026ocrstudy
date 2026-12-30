package com.zhiyue.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.zhiyue.common.BizException;
import com.zhiyue.common.UserContext;
import com.zhiyue.dto.MasteryOverview;
import com.zhiyue.dto.TrendPoint;
import com.zhiyue.entity.KnowledgePoint;
import com.zhiyue.entity.Mastery;
import com.zhiyue.entity.MasterySnapshot;
import com.zhiyue.mapper.KnowledgePointMapper;
import com.zhiyue.mapper.MasteryMapper;
import com.zhiyue.mapper.MasterySnapshotMapper;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

import java.sql.Timestamp;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@Service
public class MasteryService {

    private final MasteryMapper masteryMapper;
    private final MasterySnapshotMapper snapshotMapper;
    private final KnowledgePointMapper knowledgePointMapper;
    private final JdbcTemplate jdbcTemplate;

    public MasteryService(MasteryMapper masteryMapper,
                          MasterySnapshotMapper snapshotMapper,
                          KnowledgePointMapper knowledgePointMapper,
                          JdbcTemplate jdbcTemplate) {
        this.masteryMapper = masteryMapper;
        this.snapshotMapper = snapshotMapper;
        this.knowledgePointMapper = knowledgePointMapper;
        this.jdbcTemplate = jdbcTemplate;
    }

    public MasteryOverview overview() {
        return overview(null);
    }

    public MasteryOverview overview(String subject) {
        List<Mastery> records = masteryMapper.selectList(null);
        Map<String, KnowledgePoint> points = loadPoints(records.stream().map(Mastery::getKpCode).toList());
        if (subject != null && !subject.isBlank()) {
            records = records.stream()
                    .filter(record -> {
                        KnowledgePoint point = points.get(record.getKpCode());
                        return point != null && subject.equals(point.getSubject());
                    })
                    .toList();
        }

        int[] buckets = new int[4];
        for (Mastery record : records) {
            double score = record.getScore() == null ? 0 : record.getScore().doubleValue();
            if (score < 0.4) {
                buckets[0]++;
            } else if (score < 0.6) {
                buckets[1]++;
            } else if (score < 0.8) {
                buckets[2]++;
            } else {
                buckets[3]++;
            }
        }
        List<MasteryOverview.Bucket> distribution = List.of(
                new MasteryOverview.Bucket("0-0.4", buckets[0]),
                new MasteryOverview.Bucket("0.4-0.6", buckets[1]),
                new MasteryOverview.Bucket("0.6-0.8", buckets[2]),
                new MasteryOverview.Bucket("0.8-1.0", buckets[3])
        );

        List<MasteryOverview.WeakPoint> weak = records.stream()
                .map(record -> {
                    KnowledgePoint point = points.get(record.getKpCode());
                    double mastery = record.getScore() == null ? 0 : record.getScore().doubleValue();
                    double weight = point == null || point.getExamWeight() == null
                            ? 1.0 : point.getExamWeight().doubleValue();
                    return new MasteryOverview.WeakPoint(record.getKpCode(),
                            point == null ? record.getKpCode() : point.getName(),
                            mastery, (1 - mastery) * weight,
                            weight,
                            point == null ? null : point.getChapter());
                })
                .sorted(Comparator.comparingDouble(MasteryOverview.WeakPoint::priority).reversed())
                .limit(5)
                .toList();

        Long userId = UserContext.getUserId();
        List<Map<String, Object>> errorTypes;
        // 只统计真正错题的错因：正确/未批改的题没有错因，历史数据里即便写了也不能算进分布
        if (subject == null || subject.isBlank()) {
            errorTypes = jdbcTemplate.queryForList("""
                    SELECT qa.error_type AS type, COUNT(*) AS count
                    FROM question_analysis qa
                    JOIN question q ON q.id = qa.question_id AND q.user_id = qa.user_id
                    JOIN parse_task t ON t.id = qa.task_id AND t.user_id = qa.user_id AND t.deleted = 0
                    WHERE qa.user_id = ? AND qa.error_type IS NOT NULL AND qa.error_type <> ''
                      AND q.mark_type IN ('wrong', 'half')
                    GROUP BY qa.error_type
                    """, userId);
        } else {
            errorTypes = jdbcTemplate.queryForList("""
                    SELECT qa.error_type AS type, COUNT(*) AS count
                    FROM question_analysis qa
                    JOIN question q ON q.id = qa.question_id AND q.user_id = qa.user_id
                    JOIN parse_task t ON t.id = qa.task_id AND t.user_id = qa.user_id AND t.deleted = 0
                    WHERE qa.user_id = ? AND t.subject = ?
                      AND qa.error_type IS NOT NULL AND qa.error_type <> ''
                      AND q.mark_type IN ('wrong', 'half')
                    GROUP BY qa.error_type
                    """, userId, subject);
        }

        double scoreSum = 0.0;
        Map<String, double[]> chapterAgg = new LinkedHashMap<>();
        for (Mastery record : records) {
            double score = record.getScore() == null ? 0 : record.getScore().doubleValue();
            scoreSum += score;
            KnowledgePoint kp = points.get(record.getKpCode());
            String chapter = (kp != null && kp.getChapter() != null && !kp.getChapter().isBlank())
                    ? kp.getChapter()
                    : (kp != null && kp.getName() != null ? kp.getName() : record.getKpCode());
            double[] agg = chapterAgg.computeIfAbsent(chapter, k -> new double[2]);
            agg[0] += score;
            agg[1] += 1;
        }
        double overallMastery = records.isEmpty() ? 0.0 : Math.round((scoreSum / records.size()) * 1000.0) / 1000.0;
        List<MasteryOverview.ChapterMastery> chapterDistribution = chapterAgg.entrySet().stream()
                .map(e -> new MasteryOverview.ChapterMastery(
                        e.getKey(),
                        Math.round((e.getValue()[0] / e.getValue()[1]) * 1000.0) / 1000.0,
                        (int) e.getValue()[1]))
                .sorted(Comparator.comparingDouble(MasteryOverview.ChapterMastery::avgMastery))
                .toList();

        int[] archiveStats = archiveCounts(userId, subject);
        int analyzedTasks = archiveStats[0];
        int totalQuestions = archiveStats[1];
        double reviewedRate = totalQuestions > 0
                ? Math.round((archiveStats[2] * 1000.0) / totalQuestions) / 1000.0
                : 0.0;

        return new MasteryOverview(distribution, weak, errorTypes, dueReviewCount(userId, subject),
                overallMastery, chapterDistribution, analyzedTasks, totalQuestions, reviewedRate);
    }

    /** 实时统计有效试卷数、题数与人工校对数，保证看板首帧即可拿到准确归档数字，不再等画像接口或用薄弱点数猜测。 */
    private int[] archiveCounts(Long userId, String subject) {
        if (userId == null) {
            return new int[]{0, 0, 0};
        }
        Map<String, Object> row;
        if (subject == null || subject.isBlank()) {
            row = jdbcTemplate.queryForMap("""
                    SELECT
                      (SELECT COUNT(*) FROM parse_task t WHERE t.user_id = ? AND t.deleted = 0) AS tasks,
                      (SELECT COUNT(*) FROM question q
                       JOIN parse_task t ON t.id = q.task_id AND t.user_id = q.user_id AND t.deleted = 0
                       WHERE q.user_id = ?) AS questions,
                      (SELECT COUNT(*) FROM question q
                       JOIN parse_task t ON t.id = q.task_id AND t.user_id = q.user_id AND t.deleted = 0
                       WHERE q.user_id = ? AND q.is_reviewed = 1) AS reviewed
                    """, userId, userId, userId);
        } else {
            row = jdbcTemplate.queryForMap("""
                    SELECT
                      (SELECT COUNT(*) FROM parse_task t WHERE t.user_id = ? AND t.deleted = 0 AND t.subject = ?) AS tasks,
                      (SELECT COUNT(*) FROM question q
                       JOIN parse_task t ON t.id = q.task_id AND t.user_id = q.user_id AND t.deleted = 0
                       WHERE q.user_id = ? AND t.subject = ?) AS questions,
                      (SELECT COUNT(*) FROM question q
                       JOIN parse_task t ON t.id = q.task_id AND t.user_id = q.user_id AND t.deleted = 0
                       WHERE q.user_id = ? AND t.subject = ? AND q.is_reviewed = 1) AS reviewed
                    """, userId, subject, userId, subject, userId, subject);
        }
        int tasks = row.get("tasks") instanceof Number n ? n.intValue() : 0;
        int questions = row.get("questions") instanceof Number n ? n.intValue() : 0;
        int reviewed = row.get("reviewed") instanceof Number n ? n.intValue() : 0;
        return new int[]{tasks, questions, reviewed};
    }

    /** 到期复习条数与 /review/today 使用同一口径（due_at <= now），保证看板与复习页数字一致。 */
    private int dueReviewCount(Long userId, String subject) {
        Timestamp now = Timestamp.valueOf(LocalDateTime.now());
        Integer count;
        if (subject == null || subject.isBlank()) {
            count = jdbcTemplate.queryForObject("""
                    SELECT COUNT(*) FROM review_item r
                    JOIN question q ON q.id = r.question_id AND q.user_id = r.user_id
                    JOIN parse_task t ON t.id = q.task_id AND t.user_id = r.user_id AND t.deleted = 0
                    WHERE r.user_id = ? AND r.due_at <= ?
                    """, Integer.class, userId, now);
        } else {
            count = jdbcTemplate.queryForObject("""
                    SELECT COUNT(*) FROM review_item r
                    JOIN question q ON q.id = r.question_id AND q.user_id = r.user_id
                    JOIN parse_task t ON t.id = q.task_id AND t.user_id = r.user_id AND t.deleted = 0
                    WHERE r.user_id = ? AND r.due_at <= ? AND t.subject = ?
                    """, Integer.class, userId, now, subject);
        }
        return count == null ? 0 : count;
    }

    public List<TrendPoint> trend() {
        return trend(null);
    }

    public List<TrendPoint> trend(String subject) {
        List<String> subjectKps = null;
        if (subject != null && !subject.isBlank()) {
            subjectKps = knowledgePointMapper.selectList(new LambdaQueryWrapper<KnowledgePoint>()
                            .eq(KnowledgePoint::getSubject, subject))
                    .stream().map(KnowledgePoint::getCode).toList();
            if (subjectKps.isEmpty()) {
                return List.of();
            }
        }
        List<MasterySnapshot> snapshots = new ArrayList<>(snapshotMapper.selectList(new LambdaQueryWrapper<MasterySnapshot>()
                .in(subjectKps != null, MasterySnapshot::getKpCode, subjectKps)
                .orderByDesc(MasterySnapshot::getCreatedAt)
                .orderByDesc(MasterySnapshot::getId)
                .last("limit 200")));
        Collections.reverse(snapshots);
        Map<String, KnowledgePoint> points = loadPoints(snapshots.stream().map(MasterySnapshot::getKpCode).toList());

        List<TrendPoint> result = new ArrayList<>();
        for (MasterySnapshot snapshot : snapshots) {
            KnowledgePoint point = points.get(snapshot.getKpCode());
            result.add(new TrendPoint(snapshot.getKpCode(),
                    point == null ? snapshot.getKpCode() : point.getName(),
                    snapshot.getExamScore(), snapshot.getMasteryAfter(), snapshot.getCreatedAt()));
        }
        return result;
    }

    private Map<String, KnowledgePoint> loadPoints(List<String> codes) {
        Map<String, KnowledgePoint> points = new HashMap<>();
        if (codes.isEmpty()) {
            return points;
        }
        knowledgePointMapper.selectList(new LambdaQueryWrapper<KnowledgePoint>()
                        .in(KnowledgePoint::getCode, codes))
                .forEach(point -> points.put(point.getCode(), point));
        return points;
    }
}
