package com.zhiyue.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.zhiyue.common.BizException;
import com.zhiyue.common.UserContext;
import com.zhiyue.dto.ReviewEnqueueResponse;
import com.zhiyue.dto.ReviewItemView;
import com.zhiyue.entity.Question;
import com.zhiyue.entity.ReviewItem;
import com.zhiyue.mapper.QuestionMapper;
import com.zhiyue.mapper.ReviewItemMapper;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

import java.nio.charset.StandardCharsets;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

@Service
public class FsrsService {

    private static final int MIN_DIFFICULTY = 1;
    private static final int MAX_DIFFICULTY = 10;
    private static final double MIN_STABILITY = 0.5;
    private static final double MAX_STABILITY_DAYS = 36500.0;

    private final ReviewItemMapper reviewItemMapper;
    private final QuestionMapper questionMapper;
    private final JdbcTemplate jdbcTemplate;
    private final ObjectMapper objectMapper;

    public FsrsService(ReviewItemMapper reviewItemMapper,
                       QuestionMapper questionMapper,
                       JdbcTemplate jdbcTemplate,
                       ObjectMapper objectMapper) {
        this.reviewItemMapper = reviewItemMapper;
        this.questionMapper = questionMapper;
        this.jdbcTemplate = jdbcTemplate;
        this.objectMapper = objectMapper;
    }

    public List<ReviewItemView> today() {
        return today(null);
    }

    public List<ReviewItemView> today(String subject) {
        Long userId = UserContext.getUserId();
        String sql = """
                SELECT r.id, r.question_id, q.task_id AS task_id, q.qid, q.stem, q.answer_text, r.state, r.stability, r.difficulty,
                       r.due_at, r.reps, r.lapses, qa.error_type, qa.claims_json, qa.citations_json,
                       t.subject AS subject,
                       COALESCE(f.original_name, t.task_no) AS task_title,
                       (SELECT qk.kp_code FROM question_kp qk
                         WHERE qk.question_id = r.question_id AND qk.user_id = r.user_id
                         ORDER BY qk.confidence DESC, qk.id ASC LIMIT 1) AS kp_code,
                       (SELECT kp.name FROM question_kp qk
                         JOIN knowledge_point kp ON kp.code = qk.kp_code
                         WHERE qk.question_id = r.question_id AND qk.user_id = r.user_id
                         ORDER BY qk.confidence DESC, qk.id ASC LIMIT 1) AS kp_name
                FROM review_item r
                JOIN question q ON q.id = r.question_id AND q.user_id = r.user_id
                JOIN parse_task t ON t.id = q.task_id AND t.user_id = r.user_id AND t.deleted = 0
                LEFT JOIN file_record f ON f.id = t.file_id AND f.user_id = r.user_id
                LEFT JOIN question_analysis qa ON qa.question_id = r.question_id AND qa.user_id = r.user_id
                WHERE r.user_id = ? AND r.due_at <= ?
                """;
        java.sql.Timestamp now = java.sql.Timestamp.valueOf(LocalDateTime.now());
        List<Map<String, Object>> rows;
        String orderBy = " ORDER BY CASE WHEN r.state = 'RELEARNING' THEN 1 ELSE 0 END, r.due_at ASC, r.id ASC";
        if (subject == null || subject.isBlank()) {
            rows = jdbcTemplate.queryForList(sql + orderBy, userId, now);
        } else {
            rows = jdbcTemplate.queryForList(sql + " AND t.subject = ?" + orderBy, userId, now, subject);
        }

        return rows.stream().map(row -> new ReviewItemView(
                ((Number) row.get("id")).longValue(),
                ((Number) row.get("question_id")).longValue(),
                row.get("task_id") == null ? null : ((Number) row.get("task_id")).longValue(),
                row.get("qid") == null ? null : asText(row.get("qid")),
                row.get("stem") == null ? "" : asText(row.get("stem")),
                row.get("answer_text") == null ? null : asText(row.get("answer_text")),
                String.valueOf(row.get("state")),
                row.get("stability") == null ? null : ((Number) row.get("stability")).doubleValue(),
                row.get("difficulty") == null ? null : ((Number) row.get("difficulty")).doubleValue(),
                row.get("due_at") == null ? null : ((java.sql.Timestamp) row.get("due_at")).toLocalDateTime(),
                row.get("reps") == null ? 0 : ((Number) row.get("reps")).intValue(),
                row.get("lapses") == null ? 0 : ((Number) row.get("lapses")).intValue(),
                row.get("error_type") == null ? null : asText(row.get("error_type")),
                row.get("claims_json") == null ? null : asText(row.get("claims_json")),
                parseCitations(row.get("citations_json") == null ? null : asText(row.get("citations_json"))),
                row.get("subject") == null ? null : asText(row.get("subject")),
                row.get("task_title") == null ? null : asText(row.get("task_title")),
                row.get("kp_code") == null ? null : asText(row.get("kp_code")),
                row.get("kp_name") == null ? null : asText(row.get("kp_name"))
        )).toList();
    }

    public ReviewEnqueueResponse enqueue(Long questionId) {
        if (questionId == null) {
            throw new BizException("questionId 不能为空");
        }
        Question question = questionMapper.selectById(questionId);
        if (question == null) {
            throw new BizException(404, "题目不存在");
        }

        ReviewItem item = reviewItemMapper.selectOne(new LambdaQueryWrapper<ReviewItem>()
                .eq(ReviewItem::getQuestionId, questionId));
        boolean added = false;
        if (item == null) {
            item = new ReviewItem();
            item.setUserId(UserContext.getUserId());
            item.setQuestionId(questionId);
            item.setState("NEW");
            item.setStability(java.math.BigDecimal.valueOf(1.0));
            item.setDifficulty(java.math.BigDecimal.valueOf(5.0));
            item.setDueAt(LocalDateTime.now());
            item.setReps(0);
            item.setLapses(0);
            try {
                reviewItemMapper.insert(item);
                added = true;
            } catch (DataIntegrityViolationException ex) {
                item = reviewItemMapper.selectOne(new LambdaQueryWrapper<ReviewItem>()
                        .eq(ReviewItem::getQuestionId, questionId));
                if (item == null) {
                    throw ex;
                }
            }
        }

        Long totalDue = reviewItemMapper.selectCount(new LambdaQueryWrapper<ReviewItem>()
                .le(ReviewItem::getDueAt, LocalDateTime.now()));
        return new ReviewEnqueueResponse(added, totalDue == null ? 0 : totalDue.intValue(), toView(item));
    }

    public ReviewItemView rate(Long itemId, Integer rating) {
        if (rating == null || rating < 1 || rating > 4) {
            throw new BizException("评分必须为 1-4");
        }
        ReviewItem item = reviewItemMapper.selectById(itemId);
        if (item == null) {
            throw new BizException(404, "复习条目不存在");
        }

        String state = item.getState() == null ? "NEW" : item.getState();
        double difficulty = item.getDifficulty() == null ? 5.0 : item.getDifficulty().doubleValue();
        double stability = item.getStability() == null ? 0 : item.getStability().doubleValue();
        int reps = (item.getReps() == null ? 0 : item.getReps()) + 1;
        int lapses = item.getLapses() == null ? 0 : item.getLapses();

        if ("NEW".equals(state) || stability <= 0) {
            stability = switch (rating) {
                case 1 -> 1.0;
                case 2 -> 2.0;
                case 3 -> 4.0;
                default -> 7.0;
            };
            state = rating == 1 ? "RELEARNING" : (rating >= 3 ? "REVIEW" : "LEARNING");
        } else {
            switch (rating) {
                case 1 -> {
                    difficulty += 0.8;
                    stability = Math.max(0.5, stability * 0.5);
                    state = "RELEARNING";
                    lapses++;
                }
                case 2 -> {
                    difficulty += 0.3;
                    stability = Math.max(1.0, stability * 1.2);
                    state = "LEARNING";
                }
                case 3 -> {
                    difficulty -= 0.1;
                    stability = Math.max(2.0, stability * 2.0);
                    state = "REVIEW";
                }
                default -> {
                    difficulty -= 0.3;
                    stability = Math.max(3.0, stability * 3.0);
                    state = "REVIEW";
                }
            }
        }

        difficulty = Math.min(MAX_DIFFICULTY, Math.max(MIN_DIFFICULTY, difficulty));
        if (!Double.isFinite(stability)) {
            stability = MIN_STABILITY;
        }
        stability = Math.min(MAX_STABILITY_DAYS, Math.max(MIN_STABILITY, stability));
        LocalDateTime now = LocalDateTime.now();
        // 评分 1（忘记）仍保留今日到期，配合 today() 中的 RELEARNING 优先级排到队列尾部再练
        LocalDateTime dueAt = rating == 1
                ? now
                : now.plusDays(Math.max(1L, Math.round(stability)));

        item.setState(state);
        item.setDifficulty(java.math.BigDecimal.valueOf(difficulty));
        item.setStability(java.math.BigDecimal.valueOf(stability));
        item.setDueAt(dueAt);
        item.setLastReview(now);
        item.setLastRating(rating);
        item.setReps(reps);
        item.setLapses(lapses);
        reviewItemMapper.updateById(item);

        return toView(item);
    }

    private ReviewItemView toView(ReviewItem item) {
        List<Map<String, Object>> questions = jdbcTemplate.queryForList("""
                SELECT qid, stem, answer_text, task_id FROM question WHERE id = ? AND user_id = ?
                """, item.getQuestionId(), item.getUserId());
        List<Map<String, Object>> analysis = jdbcTemplate.queryForList("""
                SELECT error_type, claims_json, citations_json FROM question_analysis
                WHERE question_id = ? AND user_id = ? LIMIT 1
                """, item.getQuestionId(), item.getUserId());

        String qid = questions.isEmpty() || questions.get(0).get("qid") == null
                ? null : asText(questions.get(0).get("qid"));
        String stem = questions.isEmpty() || questions.get(0).get("stem") == null
                ? "" : asText(questions.get(0).get("stem"));
        String studentAnswer = questions.isEmpty() || questions.get(0).get("answer_text") == null
                ? null : asText(questions.get(0).get("answer_text"));
        String errorType = analysis.isEmpty() || analysis.get(0).get("error_type") == null
                ? null : asText(analysis.get(0).get("error_type"));
        String explanation = analysis.isEmpty() || analysis.get(0).get("claims_json") == null
                ? null : asText(analysis.get(0).get("claims_json"));
        List<String> citations = analysis.isEmpty() || analysis.get(0).get("citations_json") == null
                ? List.of() : parseCitations(asText(analysis.get(0).get("citations_json")));

        String subject = null;
        String taskTitle = null;
        Long taskId = null;
        if (!questions.isEmpty() && questions.get(0).get("task_id") instanceof Number tid) {
            taskId = tid.longValue();
            List<Map<String, Object>> tasks = jdbcTemplate.queryForList("""
                    SELECT t.subject, COALESCE(f.original_name, t.task_no) AS task_title
                    FROM parse_task t
                    LEFT JOIN file_record f ON f.id = t.file_id AND f.user_id = t.user_id
                    WHERE t.id = ? AND t.user_id = ? AND t.deleted = 0
                    """, taskId, item.getUserId());
            if (!tasks.isEmpty()) {
                subject = tasks.get(0).get("subject") == null ? null : asText(tasks.get(0).get("subject"));
                taskTitle = tasks.get(0).get("task_title") == null ? null : asText(tasks.get(0).get("task_title"));
            }
        }

        String kpCode = null;
        String kpName = null;
        List<Map<String, Object>> kps = jdbcTemplate.queryForList("""
                SELECT qk.kp_code, kp.name AS kp_name
                FROM question_kp qk
                LEFT JOIN knowledge_point kp ON kp.code = qk.kp_code
                WHERE qk.question_id = ? AND qk.user_id = ?
                ORDER BY qk.confidence DESC, qk.id ASC LIMIT 1
                """, item.getQuestionId(), item.getUserId());
        if (!kps.isEmpty()) {
            kpCode = kps.get(0).get("kp_code") == null ? null : asText(kps.get(0).get("kp_code"));
            kpName = kps.get(0).get("kp_name") == null ? null : asText(kps.get(0).get("kp_name"));
        }

        return new ReviewItemView(item.getId(), item.getQuestionId(), taskId, qid, stem, studentAnswer,
                item.getState(),
                item.getStability() == null ? null : item.getStability().doubleValue(),
                item.getDifficulty() == null ? null : item.getDifficulty().doubleValue(),
                item.getDueAt(),
                item.getReps() == null ? 0 : item.getReps(),
                item.getLapses() == null ? 0 : item.getLapses(),
                errorType, explanation, citations, subject, taskTitle, kpCode, kpName);
    }

    private static String asText(Object value) {
        if (value == null) {
            return null;
        }
        if (value instanceof byte[] bytes) {
            return new String(bytes, StandardCharsets.UTF_8);
        }
        return String.valueOf(value);
    }

    private List<String> parseCitations(String json) {
        if (json == null || json.isBlank()) {
            return List.of();
        }
        try {
            JsonNode root = objectMapper.readTree(json);
            List<String> codes = new ArrayList<>();
            for (JsonNode item : root) {
                for (JsonNode code : item.path("chunk_codes")) {
                    codes.add(code.asText());
                }
            }
            return codes;
        } catch (Exception ex) {
            return List.of();
        }
    }
}
