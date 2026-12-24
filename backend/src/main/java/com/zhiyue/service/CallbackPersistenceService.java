package com.zhiyue.service;

import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDateTime;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@Service
public class CallbackPersistenceService {
    private static final org.slf4j.Logger log =
            org.slf4j.LoggerFactory.getLogger(CallbackPersistenceService.class);


    private final JdbcTemplate jdbcTemplate;

    public CallbackPersistenceService(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @Transactional
    public Map<String, Object> persist(long taskId, long userId, JsonNode result) {
        Map<Long, String> previousMarks = new LinkedHashMap<>();
        for (Map<String, Object> row : jdbcTemplate.queryForList(
                "SELECT id, mark_type FROM question WHERE user_id=? AND task_id=?", userId, taskId)) {
            previousMarks.put(((Number) row.get("id")).longValue(), String.valueOf(row.get("mark_type")));
        }
        Map<Integer, Long> pageIds = persistPages(taskId, userId, result.path("pages"));
        Map<String, Long> questionIds = persistQuestions(taskId, userId, result.path("questions"), pageIds);
        // 回调载荷是一整轮快照。先清除旧派生结果，空数组也表示本轮已无该项。
        jdbcTemplate.update("DELETE FROM question_analysis WHERE user_id=? AND task_id=?", userId, taskId);
        jdbcTemplate.update("DELETE FROM variant_question WHERE user_id=? AND task_id=?", userId, taskId);
        for (Long questionId : questionIds.values()) {
            jdbcTemplate.update("DELETE FROM question_kp WHERE user_id=? AND question_id=?", userId, questionId);
        }
        int kpLinks = persistQuestionKps(userId, result.path("questions"), questionIds);
        int analyses = persistAnalyses(taskId, userId, result.path("analyses"), questionIds);
        int variants = persistVariants(taskId, userId, result.path("variants"), questionIds);
        int enqueued = synchronizeReviews(taskId, userId, previousMarks);
        int masteryUpdates = persistMasteryUpdates(taskId, userId, result.path("questions"), questionIds);
        persistSummary(taskId, userId, result);

        Map<String, Object> stats = new LinkedHashMap<>();
        stats.put("pages", pageIds.size());
        stats.put("questions", questionIds.size());
        stats.put("kpLinks", kpLinks);
        stats.put("analyses", analyses);
        stats.put("variants", variants);
        stats.put("reviewEnqueued", enqueued);
        stats.put("masteryUpdates", masteryUpdates);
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
            String originalStem = text(question, "originalStem") != null ? text(question, "originalStem") : stem;
            String answer = text(question, "answerText");
            String originalAnswer = text(question, "originalAnswer") != null ? text(question, "originalAnswer") : answer;
            String markType = text(question, "markType") == null ? "none" : text(question, "markType");
            String bbox = json(question, "bbox");
            String bboxCoord = text(question, "bboxCoord") == null ? "processed" : text(question, "bboxCoord");
            int needsReview = question.path("needsReview").asBoolean(false) ? 1 : 0;
            String vlmCandidateStem = text(question, "vlmCandidateStem");
            String vlmCandidateAnswer = text(question, "vlmCandidateAnswer");
            String reviewReason = text(question, "reviewReason");
            Double vlmEditRatio = doubleOrNull(question, "vlmEditRatio");

            List<Map<String, Object>> existing = jdbcTemplate.queryForList(
                    "SELECT id, is_reviewed FROM question WHERE user_id=? AND task_id=? AND qid=?",
                    userId, taskId, qid);
            boolean needUpdate = !existing.isEmpty();
            boolean raced = false;
            if (existing.isEmpty()) {
                try {
                    jdbcTemplate.update("""
                            INSERT INTO question (user_id, task_id, page_id, qid, bbox, bbox_coord, stem, original_stem,
                                                  answer_text, original_answer, mark_type, score, full_score, difficulty,
                                                  ocr_confidence, needs_review, is_reviewed, source,
                                                  vlm_candidate_stem, vlm_candidate_answer, review_reason, vlm_edit_ratio)
                            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 'ai', ?, ?, ?, ?)
                            """, userId, taskId, pageId, qid, bbox, bboxCoord, stem, originalStem, answer, originalAnswer,
                            markType, doubleOrNull(question, "score"), doubleOrNull(question, "fullScore"),
                            doubleOrNull(question, "difficulty"), doubleOrNull(question, "ocrConfidence"),
                            needsReview, vlmCandidateStem, vlmCandidateAnswer, reviewReason, vlmEditRatio);
                } catch (org.springframework.dao.DuplicateKeyException dup) {
                    // 并发回调：另一条线程先插入了同一 (task_id, qid)，用当前读穿透 REPEATABLE READ 快照并走更新
                    raced = true;
                    needUpdate = true;
                    log.debug("question already inserted concurrently task={} qid={}", taskId, qid);
                }
                existing = jdbcTemplate.queryForList(
                        raced
                                ? "SELECT id, is_reviewed FROM question WHERE user_id=? AND task_id=? AND qid=? FOR UPDATE"
                                : "SELECT id, is_reviewed FROM question WHERE user_id=? AND task_id=? AND qid=?",
                        userId, taskId, qid);
            }
            if (existing.isEmpty()) {
                continue;
            }
            long qRowId = ((Number) existing.get(0).get("id")).longValue();
            boolean alreadyReviewed = existing.get(0).get("is_reviewed") instanceof Number n && n.intValue() == 1;
            if (needUpdate && !alreadyReviewed) {
                jdbcTemplate.update("""
                        UPDATE question SET page_id=?, bbox=?, bbox_coord=?, stem=?, answer_text=?, mark_type=?,
                                            score=?, full_score=?, difficulty=?, ocr_confidence=?, needs_review=?,
                                            vlm_candidate_stem=?, vlm_candidate_answer=?, review_reason=?, vlm_edit_ratio=?
                        WHERE id=?
                        """, pageId, bbox, bboxCoord, stem, answer, markType,
                        doubleOrNull(question, "score"), doubleOrNull(question, "fullScore"),
                        doubleOrNull(question, "difficulty"), doubleOrNull(question, "ocrConfidence"),
                        needsReview, vlmCandidateStem, vlmCandidateAnswer, reviewReason, vlmEditRatio,
                        qRowId);
            }
            questionIds.put(qid, qRowId);
        }
        // 重新归因时旧 qid 可能不再出现：先清理其子表，再删题目本身
        List<Map<String, Object>> stale = jdbcTemplate.queryForList(
                "SELECT id, qid FROM question WHERE user_id=? AND task_id=?", userId, taskId);
        for (Map<String, Object> row : stale) {
            String qid = String.valueOf(row.get("qid"));
            if (!questionIds.containsKey(qid)) {
                long questionId = ((Number) row.get("id")).longValue();
                jdbcTemplate.update("DELETE FROM socratic_message WHERE user_id=? AND question_id=?", userId, questionId);
                jdbcTemplate.update("DELETE FROM review_item WHERE user_id=? AND question_id=?", userId, questionId);
                jdbcTemplate.update("DELETE FROM question_analysis WHERE user_id=? AND question_id=?", userId, questionId);
                jdbcTemplate.update("DELETE FROM question_kp WHERE user_id=? AND question_id=?", userId, questionId);
                jdbcTemplate.update("DELETE FROM variant_question WHERE user_id=? AND question_id=?", userId, questionId);
                jdbcTemplate.update("DELETE FROM question WHERE id=?", questionId);
            }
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

    private int synchronizeReviews(long taskId, long userId, Map<Long, String> previousMarks) {
        int inserted = 0;
        LocalDateTime now = LocalDateTime.now();
        for (Map<String, Object> question : jdbcTemplate.queryForList(
                "SELECT id, mark_type FROM question WHERE user_id=? AND task_id=?", userId, taskId)) {
            long questionId = ((Number) question.get("id")).longValue();
            String mark = String.valueOf(question.get("mark_type"));
            if (!"wrong".equals(mark) && !"half".equals(mark)) {
                String previous = previousMarks.get(questionId);
                if ("wrong".equals(previous) || "half".equals(previous)) {
                    jdbcTemplate.update("DELETE FROM review_item WHERE user_id=? AND question_id=?", userId, questionId);
                }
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
        BigDecimal vlmTriggerRate = decimalOrNull(result, "vlmTriggerRate");
        BigDecimal citationViolationRate = decimalOrNull(result, "citationViolationRate");
        BigDecimal refusalRate = decimalOrNull(result, "refusalRate");
        Integer count = jdbcTemplate.queryForObject(
                "SELECT COUNT(*) FROM analysis_result WHERE user_id=? AND task_id=?",
                Integer.class, userId, taskId);
        if (count != null && count > 0) {
            jdbcTemplate.update("""
                    UPDATE analysis_result
                    SET summary=?, weak_points=?, model=?, prompt_ver=?,
                        vlm_trigger_rate=COALESCE(?, vlm_trigger_rate),
                        citation_violation_rate=COALESCE(?, citation_violation_rate),
                        refusal_rate=COALESCE(?, refusal_rate)
                    WHERE user_id=? AND task_id=?
                    """, summary, weakPoints, model, promptVer,
                    vlmTriggerRate, citationViolationRate, refusalRate, userId, taskId);
            return;
        }
        jdbcTemplate.update("""
                INSERT INTO analysis_result
                    (user_id, task_id, summary, weak_points, model, prompt_ver,
                     vlm_trigger_rate, citation_violation_rate, refusal_rate)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, userId, taskId, summary, weakPoints, model, promptVer,
                vlmTriggerRate, citationViolationRate, refusalRate);
    }

    /** 试卷批改结果 -> 掌握度写回（与变式批改共用同一套贝叶斯/指数滑动口径） */
    private int persistMasteryUpdates(long taskId, long userId, JsonNode questions, Map<String, Long> questionIds) {
        Map<String, List<Double>> observations = new LinkedHashMap<>();
        for (JsonNode question : questions) {
            String markType = text(question, "markType");
            Double value = switch (markType == null ? "" : markType) {
                case "correct" -> 0.9;
                case "half" -> 0.45;
                case "wrong" -> 0.2;
                default -> null;
            };
            if (value == null || questionIds.get(text(question, "qid")) == null) {
                continue;
            }
            for (JsonNode kp : question.path("kpCodes")) {
                String code = kp.asText();
                if (code == null || code.isBlank()) {
                    continue;
                }
                observations.computeIfAbsent(code, key -> new java.util.ArrayList<>()).add(value);
            }
        }
        int applied = 0;
        for (Map.Entry<String, List<Double>> entry : observations.entrySet()) {
            String kpCode = entry.getKey();
            List<Double> values = entry.getValue();
            double ratio = values.stream().mapToDouble(Double::doubleValue).average().orElse(0.5);
            Integer done = jdbcTemplate.queryForObject(
                    "SELECT COUNT(*) FROM mastery_snapshot WHERE user_id=? AND task_id=? AND kp_code=?",
                    Integer.class, userId, taskId, kpCode);
            if (done != null && done > 0) {
                continue; // 同一任务重复回调不重复计入
            }
            applyMasteryEvidence(userId, taskId, kpCode, ratio);
            applied++;
        }
        return applied;
    }

    private void applyMasteryEvidence(long userId, long taskId, String kpCode, double ratio) {
        double deltaEvidence = 0.6;
        List<Map<String, Object>> rows = jdbcTemplate.queryForList(
                "SELECT id, score, evidence FROM mastery WHERE user_id=? AND kp_code=?", userId, kpCode);
        Double before = null;
        double evidenceBefore = 0.0;
        if (!rows.isEmpty()) {
            Map<String, Object> row = rows.get(0);
            if (row.get("score") != null) {
                before = ((Number) row.get("score")).doubleValue();
            }
            if (row.get("evidence") != null) {
                evidenceBefore = ((Number) row.get("evidence")).doubleValue();
            }
        }
        double after = before == null
                ? (ratio * deltaEvidence + 0.5) / (deltaEvidence + 1.0)
                : Math.max(0.0, Math.min(1.0, 0.25 * ratio + 0.75 * before));
        double evidence = evidenceBefore + deltaEvidence;
        String status = evidence >= 2.0 ? "sufficient" : "insufficient";
        BigDecimal afterValue = BigDecimal.valueOf(after).setScale(3, RoundingMode.HALF_UP);
        BigDecimal evidenceValue = BigDecimal.valueOf(evidence).setScale(2, RoundingMode.HALF_UP);
        if (rows.isEmpty()) {
            try {
                jdbcTemplate.update("""
                        INSERT INTO mastery (user_id, kp_code, score, evidence, evidence_status, updated_at)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """, userId, kpCode, afterValue, evidenceValue, status, LocalDateTime.now());
            } catch (DuplicateKeyException ex) {
                jdbcTemplate.update("""
                        UPDATE mastery SET score=?, evidence=?, evidence_status=?, updated_at=?
                        WHERE user_id=? AND kp_code=?
                        """, afterValue, evidenceValue, status, LocalDateTime.now(), userId, kpCode);
            }
        } else {
            jdbcTemplate.update("""
                    UPDATE mastery SET score=?, evidence=?, evidence_status=?, updated_at=? WHERE id=?
                    """, afterValue, evidenceValue, status, LocalDateTime.now(), rows.get(0).get("id"));
        }
        jdbcTemplate.update("""
                INSERT INTO mastery_snapshot (user_id, task_id, kp_code, exam_score, mastery_before, mastery_after, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """, userId, taskId, kpCode, BigDecimal.valueOf(ratio).setScale(3, RoundingMode.HALF_UP),
                before == null ? null : BigDecimal.valueOf(before).setScale(3, RoundingMode.HALF_UP),
                afterValue, LocalDateTime.now());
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

    private static BigDecimal decimalOrNull(JsonNode node, String field) {
        return node.hasNonNull(field) ? BigDecimal.valueOf(node.get(field).asDouble()) : null;
    }

    private static String json(JsonNode node, String field) {
        return node.hasNonNull(field) ? node.get(field).toString() : null;
    }
}
