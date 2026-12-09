package com.zhiyue.service;

import com.zhiyue.common.BizException;
import com.zhiyue.common.UserContext;
import com.zhiyue.dto.ReviewItemView;
import com.zhiyue.entity.ReviewItem;
import com.zhiyue.mapper.ReviewItemMapper;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;

@Service
public class FsrsService {

    private static final int MIN_DIFFICULTY = 1;
    private static final int MAX_DIFFICULTY = 10;

    private final ReviewItemMapper reviewItemMapper;
    private final JdbcTemplate jdbcTemplate;

    public FsrsService(ReviewItemMapper reviewItemMapper, JdbcTemplate jdbcTemplate) {
        this.reviewItemMapper = reviewItemMapper;
        this.jdbcTemplate = jdbcTemplate;
    }

    public List<ReviewItemView> today() {
        Long userId = UserContext.getUserId();
        List<Map<String, Object>> rows = jdbcTemplate.queryForList("""
                SELECT r.id, r.question_id, q.stem, r.state, r.stability, r.difficulty,
                       r.due_at, r.reps, r.lapses
                FROM review_item r
                LEFT JOIN question q ON q.id = r.question_id
                WHERE r.user_id = ? AND r.due_at <= NOW()
                ORDER BY r.due_at ASC
                """, userId);

        return rows.stream().map(row -> new ReviewItemView(
                ((Number) row.get("id")).longValue(),
                ((Number) row.get("question_id")).longValue(),
                row.get("stem") == null ? "" : String.valueOf(row.get("stem")),
                String.valueOf(row.get("state")),
                row.get("stability") == null ? null : ((Number) row.get("stability")).doubleValue(),
                row.get("difficulty") == null ? null : ((Number) row.get("difficulty")).doubleValue(),
                row.get("due_at") == null ? null : ((java.sql.Timestamp) row.get("due_at")).toLocalDateTime(),
                row.get("reps") == null ? 0 : ((Number) row.get("reps")).intValue(),
                row.get("lapses") == null ? 0 : ((Number) row.get("lapses")).intValue()
        )).toList();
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
            state = rating >= 3 ? "REVIEW" : "LEARNING";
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
        LocalDateTime now = LocalDateTime.now();
        LocalDateTime dueAt = now.plusDays(Math.max(1L, Math.round(stability)));

        item.setState(state);
        item.setDifficulty(java.math.BigDecimal.valueOf(difficulty));
        item.setStability(java.math.BigDecimal.valueOf(stability));
        item.setDueAt(dueAt);
        item.setLastReview(now);
        item.setLastRating(rating);
        item.setReps(reps);
        item.setLapses(lapses);
        reviewItemMapper.updateById(item);

        return new ReviewItemView(item.getId(), item.getQuestionId(), "",
                state, stability, difficulty, dueAt, reps, lapses);
    }
}
