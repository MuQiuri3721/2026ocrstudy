package com.zhiyue.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.zhiyue.common.BizException;
import com.zhiyue.common.UserContext;
import com.zhiyue.controller.NoteController;
import com.zhiyue.dto.RegisterRequest;
import com.zhiyue.entity.SysUser;
import com.zhiyue.mapper.SysUserMapper;
import com.zhiyue.mapper.UserStudyNoteMapper;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

import java.time.LocalDateTime;
import java.util.LinkedHashMap;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doNothing;

@SpringBootTest
@ActiveProfiles("test")
class AuditRegressionsTest {

    private static final String PHONE = "13800138999";
    private static final String EMAIL = "audit-limit@example.com";

    @Autowired
    private AuthService authService;

    @Autowired
    private CaptchaService captchaService;

    @Autowired
    private VerificationCodeStore codeStore;

    @Autowired
    private SysUserMapper userMapper;

    @Autowired
    private NoteController noteController;

    @Autowired
    private UserStudyNoteMapper noteMapper;

    @Autowired
    private MasteryService masteryService;

    @Autowired
    private FsrsService fsrsService;

    @MockBean
    private VerificationSender emailSender;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @BeforeEach
    void setUp() {
        doNothing().when(emailSender).send(anyString(), anyString());
        UserContext.set(1L, "alice");
        userMapper.delete(new LambdaQueryWrapper<SysUser>()
                .eq(SysUser::getPhone, PHONE)
                .or()
                .eq(SysUser::getUsername, "audit_sms_user"));
        codeStore.delete("sms:cooldown:" + PHONE);
        codeStore.delete("sms:daily:" + PHONE);
        codeStore.delete("sms:code:" + PHONE);
        codeStore.delete("sms:fail:" + PHONE);
        codeStore.delete("email:cooldown:" + EMAIL);
        codeStore.delete("email:daily:" + EMAIL);
        codeStore.delete("email:code:" + EMAIL);
    }

    @AfterEach
    void tearDown() {
        UserContext.clear();
    }

    @Test
    void captchaIsSingleUseEvenOnWrongInput() {
        var cap = authService.newCaptcha();
        assertThrows(BizException.class, () -> captchaService.verify(cap.captchaId(), "WRONG"));
        assertNull(codeStore.get("captcha:" + cap.captchaId()));
        BizException expired = assertThrows(BizException.class,
                () -> captchaService.verify(cap.captchaId(), "ANY"));
        assertTrue(expired.getMessage().contains("已过期"));
    }

    @Test
    void smsCodeInvalidatedAfterFiveWrongAttempts() {
        var cap = authService.newCaptcha();
        String answer = codeStore.get("captcha:" + cap.captchaId());
        authService.sendSmsCode(PHONE, cap.captchaId(), answer);
        String smsCode = codeStore.get("sms:code:" + PHONE);
        String wrongCode = "000000".equals(smsCode) ? "111111" : "000000";

        for (int i = 0; i < 4; i++) {
            BizException ex = assertThrows(BizException.class, () -> authService.register(
                    new RegisterRequest("audit_sms_user", "password123", null, PHONE, wrongCode)));
            assertTrue(ex.getMessage().contains("错误"));
        }
        BizException locked = assertThrows(BizException.class, () -> authService.register(
                new RegisterRequest("audit_sms_user", "password123", null, PHONE, wrongCode)));
        assertTrue(locked.getMessage().contains("次数过多"));
        assertNull(codeStore.get("sms:code:" + PHONE));
    }

    @Test
    void emailDailyLimitBlocksSixthRequest() {
        for (int i = 0; i < 5; i++) {
            codeStore.delete("email:cooldown:" + EMAIL);
            authService.sendEmailCode(EMAIL);
        }
        codeStore.delete("email:cooldown:" + EMAIL);
        BizException limitEx = assertThrows(BizException.class, () -> authService.sendEmailCode(EMAIL));
        assertEquals(429, limitEx.getCode());
    }

    @Test
    void noteSaveUpsertsWithoutDuplicateFailureOrLiteralNullTitle() {
        noteMapper.delete(null);
        Map<String, Object> first = new LinkedHashMap<>();
        first.put("fileId", 777L);
        first.put("title", null);
        first.put("markdown", "# 导数笔记\n第一行");
        var res1 = noteController.save(first);
        assertEquals("导数笔记", res1.data().get("title"));

        Map<String, Object> second = new LinkedHashMap<>();
        second.put("fileId", 777L);
        second.put("title", "更新标题");
        second.put("markdown", "# 导数笔记\n第二行");
        var res2 = noteController.save(second);
        assertEquals(res1.data().get("id"), res2.data().get("id"));
        assertEquals("更新标题", res2.data().get("title"));
    }

    @Test
    void masteryTrendFiltersSubjectInSqlAndReturnsLatestAscending() {
        jdbcTemplate.update("DELETE FROM mastery_snapshot");
        jdbcTemplate.update("DELETE FROM knowledge_point WHERE code IN ('KP-M-1', 'KP-P-1')");
        jdbcTemplate.update("INSERT INTO knowledge_point(code, subject, name) VALUES ('KP-M-1', 'math_high', '导数')");
        jdbcTemplate.update("INSERT INTO knowledge_point(code, subject, name) VALUES ('KP-P-1', 'physics_high', '牛顿定律')");
        LocalDateTime base = LocalDateTime.now().minusDays(2);
        jdbcTemplate.update("""
                INSERT INTO mastery_snapshot(user_id, task_id, kp_code, exam_score, mastery_before, mastery_after, created_at)
                VALUES (1, 1, 'KP-M-1', 0.8, 0.5, 0.65, ?),
                       (1, 2, 'KP-P-1', 0.7, 0.5, 0.60, ?),
                       (1, 3, 'KP-M-1', 0.9, 0.65, 0.80, ?)
                """, java.sql.Timestamp.valueOf(base),
                java.sql.Timestamp.valueOf(base.plusHours(1)),
                java.sql.Timestamp.valueOf(base.plusHours(2)));

        var mathTrend = masteryService.trend("math_high");
        assertEquals(2, mathTrend.size());
        assertEquals("KP-M-1", mathTrend.get(0).kpCode());
        assertTrue(mathTrend.get(0).createdAt().isBefore(mathTrend.get(1).createdAt()));
    }

    @Test
    void fsrsNewItemRatedAgainEntersRelearning() {
        jdbcTemplate.update("DELETE FROM review_item");
        jdbcTemplate.update("DELETE FROM question");
        jdbcTemplate.update("DELETE FROM parse_task");
        jdbcTemplate.update("INSERT INTO parse_task(id, task_no, user_id, subject) VALUES (99, 'TSK-99', 1, 'math_high')");
        jdbcTemplate.update("INSERT INTO question(id, user_id, task_id, page_id, qid, stem, mark_type) VALUES (99, 1, 99, 1, 'Q1', 's', 'wrong')");
        jdbcTemplate.update("INSERT INTO review_item(user_id, question_id, state, stability, difficulty, due_at, reps, lapses) VALUES (1, 99, 'NEW', 0, 5, ?, 0, 0)",
                java.sql.Timestamp.valueOf(LocalDateTime.now().minusHours(1)));
        Long id = jdbcTemplate.queryForObject("SELECT id FROM review_item WHERE question_id=99", Long.class);
        var view = fsrsService.rate(id, 1);
        assertEquals("RELEARNING", view.state());
    }
}
