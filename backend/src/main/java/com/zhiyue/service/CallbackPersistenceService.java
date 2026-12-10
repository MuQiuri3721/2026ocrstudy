package com.zhiyue.service;

import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDateTime;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@Service
public class CallbackPersistenceService {

    private final JdbcTemplate jdbcTemplate;

    public CallbackPersistenceService(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @Transactional
    public Map<String, Object> persist(long taskId, long userId, JsonNode result) {
        Map<Integer, Long> pageIds = persistPages(taskId, userId, result.path("pages"));
        Map<String, Long> questionIds = persistQuestions(taskId, userId, result.path("questions"), pageIds);
        int kpLinks = persistQuestionKps(userId, result.path("questions"), questionIds);
        int analyses = persistAnalyses(taskId, userId, result.path("analyses"), questionIds);
        int variants = persistVariants(taskId, userId, result.path("variants"), questionIds);
        int enqueued = enqueueWrongQuestions(userId, result.path("questions"), questionIds);
        persistSummary(taskId, userId, result);

        Map<String, Object> stats = new LinkedHashMap<>();
        stats.put("pages", pageIds.size());
        stats.put("questions", questionIds.size());
        stats.put("kpLinks", kpLinks);
        stats.put("analyses", analyses);
        stats.put("variants", variants);
        stats.put("reviewEnqueued", enqueued);
        return stats;
    }

    private Map<Integer, Long> persistPages(long taskId, long userId, JsonNode pages) {
        Map<Integer, Long> pageIds = new LinkedHashMap<>();
        for (JsonNode page : pages) {
            int pageNo = page.path("pageNo").asInt(1);
            List<Long> existing = jdbcTemplate.queryForList(
                    "SELECT id FROM doc_page WHERE user_id=? AND task_id=? AND page_no=?",
                    Long.class, userId, taskId, pageNo);
            if (existing.isEmpty()) {
                jdbcTemplate.update("""
                        INSERT INTO doc_page (user_id, task_id, page_no, raw_image_path, processed_image_path,
                                              layout_type, raw_width, raw_height, processed_width, processed_height,
                                              avg_confidence)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """, userId, taskId, pageNo, text(page, "rawImagePath"), text(page, "processedImagePath"),
                        text(page, "layout"), intOrNull(page, "rawWidth"), intOrNull(page, "rawHeight"),
                        intOrNull(page, "processedWidth"), intOrNull(page, "processedHeight"),
                        doubleOrNull(page, "avgConfidence"));
                existing = jdbcTemplate.queryForList(
                        "SELECT id FROM doc_page WHERE user_id=? AND task_id=? AND page_no=?",
                        Long.class, userId, taskId, pageNo);
            } else {
                jdbcTemplate.update("""
                        UPDATE doc_page SET raw_image_path=?, processed_image_path=?, layout_type=?,
                                            raw_width=?, raw_height=?, processed_width=?, processed_height=?,
                                            avg_confidence=?
                        WHERE id=?
                        """, text(page, "rawImagePath"), text(page, "processedImagePath"), text(page, "layout"),
                        intOrNull(page, "rawWidth"), intOrNull(page, "rawHeight"),
                        intOrNull(page, "processedWidth"), intOrNull(page, "processedHeight"),
                        doubleOrNull(page, "avgConfidence"), existing.get(0));
            }
            pageIds.put(pageNo, existing.get(0));
        }
        return pageIds;
    }

    private Map<String, Long> persistQuestions(long taskId, long userId, JsonNode questions,
                                               Map<Integer, Long> pageIds) {
        Map<String, Long> questionIds = new LinkedHashMap<>();
        long fallbackPageId = pageIds.values().stream().findFirst().orElse(0L);
        for (JsonNode question : questions) {
            String qid = text(question, "qid");
            if (qid == null || qid.isBlank()) {
                continue;
            }
            long pageId = pageIds.getOrDefault(question.path("pageNo").asInt(1), fallbackPageId);
            String stem = text(question, "stem");
            String answer = text(question, "answerText");
            String markType = text(question, "markType") == null ? "none" : text(question, "markType");
            String bbox = json(question, "bbox");
            String bboxCoord = text(question, "bboxCoord") == null ? "processed" : text(question, "bboxCoord");

            List<Long> existing = jdbcTemplate.queryForList(
                    "SELECT id FROM question WHERE user_id=? AND task_id=? AND qid=?",
                    Long.class, userId, taskId, qid);
            if (existing.isEmpty()) {
                jdbcTemplate.update("""
                        INSERT INTO question (user_id, task_id, page_id, qid, bbox, bbox_coord, stem, original_stem,
                                              answer_text, original_answer, mark_type, score, full_score, difficulty,
                                              ocr_confidence, needs_review, is_reviewed, source)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, 'ai')
                        """, userId, taskId, pageId, qid, bbox, bboxCoord, stem, stem, answer, answer,
                        markType, doubleOrNull(question, "score"), doubleOrNull(question, "fullScore"),
                        doubleOrNull(question, "difficulty"), doubleOrNull(question, "ocrConfidence"));
                existing = jdbcTemplate.queryForList(
                        "SELECT id FROM question WHERE user_id=? AND task_id=? AND qid=?",
                        Long.class, userId, taskId, qid);
            } else {
                jdbcTemplate.update("""
                        UPDATE question SET page_id=?, bbox=?, bbox_coord=?, stem=?, answer_text=?, mark_type=?,
                                            score=?, full_score=?, difficulty=?, ocr_confidence=?
                        WHERE id=?
                        """, pageId, bbox, bboxCoord, stem, answer, markType,
                        doubleOrNull(question, "score"), doubleOrNull(question, "fullScore"),
                        doubleOrNull(question, "difficulty"), doubleOrNull(question, "ocrConfidence"),
                        existing.get(0));
            }
            questionIds.put(qid, existing.get(0));
        }
        return questionIds;
    }

    private int persistQuestionKps(long userId, JsonNode questions, Map<String, Long> questionIds) {
        int inserted = 0;
        for (JsonNode question : questions) {
            Long questionId = questionIds.get(text(question, "qid"));
            if (questionId == null) {
                continue;
            }
            for (JsonNode kpCode : question.path("kpCodes")) {
                String code = kpCode.asText();
                if (code.isBlank()) {
                    continue;
                }
                Integer count = jdbcTemplate.queryForObject(
                        "SELECT COUNT(*) FROM question_kp WHERE user_id=? AND question_id=? AND kp_code=?",
                        Integer.class, userId, questionId, code);
                if (count != null && count > 0) {
                    continue;
                }
                jdbcTemplate.update("""
                        INSERT INTO question_kp (user_id, question_id, kp_code, confidence)
                        VALUES (?, ?, ?, 0.9)
                        """, userId, questionId, code);
                inserted++;
            }
        }
        return inserted;
    }

    private int persistAnalyses(long taskId, long userId, JsonNode analyses, Map<String, Long> questionIds) {
        int count = 0;
        for (JsonNode analysis : analyses) {
            Long questionId = questionIds.get(text(analysis, "qid"));
            if (questionId == null) {
                continue;
            }
            List<Long> existing = jdbcTemplate.queryForList(
                    "SELECT id FROM question_analysis WHERE user_id=? AND question_id=?",
                    Long.class, userId, questionId);
            if (existing.isEmpty()) {
                jdbcTemplate.update("""
                        INSERT INTO question_analysis (user_id, task_id, question_id, error_type, claims_json,
                                                       citations_json, root_cause_chain, min_support_sim, is_refused)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """, userId, taskId, questionId, text(analysis, "errorType"),
                        json(analysis, "claims"), json(analysis, "citations"), json(analysis, "rootCauseChain"),
                        doubleOrNull(analysis, "minSupportSim"),
                        analysis.path("isRefused").asBoolean(false) ? 1 : 0);
            } else {
                jdbcTemplate.update("""
                        UPDATE question_analysis SET error_type=?, claims_json=?, citations_json=?,
                                                     root_cause_chain=?, min_support_sim=?, is_refused=?
                        WHERE id=?
                        """, text(analysis, "errorType"), json(analysis, "claims"), json(analysis, "citations"),
                        json(analysis, "rootCauseChain"), doubleOrNull(analysis, "minSupportSim"),
                        analysis.path("isRefused").asBoolean(false) ? 1 : 0, existing.get(0));
            }
            count++;
        }
        return count;
    }

    private int persistVariants(long taskId, long userId, JsonNode variants, Map<String, Long> questionIds) {
        int inserted = 0;
        for (JsonNode variant : variants) {
            Long questionId = questionIds.get(text(variant, "qid"));
            String kpCode = text(variant, "kpCode");
            String stem = text(variant, "stem");
            if (questionId == null || kpCode == null || kpCode.isBlank() || stem == null || stem.isBlank()) {
                continue;
            }
            Integer count = jdbcTemplate.queryForObject("""
                    SELECT COUNT(*) FROM variant_question
                    WHERE user_id=? AND task_id=? AND question_id=? AND stem=?
                    """, Integer.class, userId, taskId, questionId, stem);
            if (count != null && count > 0) {
                continue;
            }
            jdbcTemplate.update("""
                    INSERT INTO variant_question (user_id, task_id, question_id, kp_code, difficulty, stem, answer, explanation)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, userId, taskId, questionId, kpCode,
                    doubleOrNull(variant, "difficulty") == null ? 1.0 : doubleOrNull(variant, "difficulty"),
                    stem, text(variant, "answer") == null ? "" : text(variant, "answer"),
                    text(variant, "explanation"));
            inserted++;
        }
        return inserted;
    }

    private int enqueueWrongQuestions(long userId, JsonNode questions, Map<String, Long> questionIds) {
        int inserted = 0;
        LocalDateTime now = LocalDateTime.now();
        for (JsonNode question : questions) {
            String markType = text(question, "markType");
            if (!"wrong".equals(markType) && !"half".equals(markType)) {
                continue;
            }
            Long questionId = questionIds.get(text(question, "qid"));
            if (questionId == null) {
                continue;
            }
            Integer count = jdbcTemplate.queryForObject(
                    "SELECT COUNT(*) FROM review_item WHERE user_id=? AND question_id=?",
                    Integer.class, userId, questionId);
            if (count != null && count > 0) {
                continue;
            }
            jdbcTemplate.update("""
                    INSERT INTO review_item (user_id, question_id, state, stability, difficulty, due_at, reps, lapses)
                    VALUES (?, ?, 'NEW', 1.0, 5.0, ?, 0, 0)
                    """, userId, questionId, now);
            inserted++;
        }
        return inserted;
    }

    private void persistSummary(long taskId, long userId, JsonNode result) {
        String summary = text(result, "summary");
        String weakPoints = json(result, "weakPoints");
        String model = text(result, "model");
        String promptVer = text(result, "promptVer");
        Integer count = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM analysis_result WHERE user_id=? AND task_id=?",
                Integer.class, userId, taskId);
        if (count != null && count > 0) {
            jdbcTemplate.update("""
                    UPDATE analysis_result SET summary=?, weak_points=?, model=?, prompt_ver=?
                    WHERE user_id=? AND task_id=?
                    """, summary, weakPoints, model, promptVer, userId, taskId);
            return;
        }
        jdbcTemplate.update("""
                INSERT INTO analysis_result (user_id, task_id, summary, weak_points, model, prompt_ver)
                VALUES (?, ?, ?, ?, ?, ?)
                """, userId, taskId, summary, weakPoints, model, promptVer);
    }

    private static String text(JsonNode node, String field) {
        return node.hasNonNull(field) ? node.get(field).asText() : null;
    }

    private static Integer intOrNull(JsonNode node, String field) {
        return node.hasNonNull(field) ? node.get(field).asInt() : null;
    }

    private static Double doubleOrNull(JsonNode node, String field) {
        return node.hasNonNull(field) ? node.get(field).asDouble() : null;
    }

    private static String json(JsonNode node, String field) {
        return node.hasNonNull(field) ? node.get(field).toString() : null;
    }
}
