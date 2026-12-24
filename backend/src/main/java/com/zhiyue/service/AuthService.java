package com.zhiyue.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.zhiyue.common.BizException;
import com.zhiyue.dto.AuthResponse;
import com.zhiyue.dto.CaptchaResponse;
import com.zhiyue.dto.LoginRequest;
import com.zhiyue.dto.RegisterRequest;
import com.zhiyue.dto.UserProfile;
import com.zhiyue.entity.SysUser;
import com.zhiyue.mapper.SysUserMapper;
import com.zhiyue.security.JwtService;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;

import java.security.SecureRandom;
import java.time.Duration;

@Service
public class AuthService {

    private static final Logger log = LoggerFactory.getLogger(AuthService.class);

    private static final Duration EMAIL_CODE_TTL = Duration.ofMinutes(10);
    private static final Duration EMAIL_COOLDOWN = Duration.ofSeconds(60);
    private static final Duration SMS_CODE_TTL = Duration.ofMinutes(5);
    private static final Duration SMS_COOLDOWN = Duration.ofSeconds(60);
    private static final Duration SMS_DAILY_WINDOW = Duration.ofHours(24);
    /** 同一账号连续失败上限与计数窗口：防止离线撞库。 */
    private static final int LOGIN_MAX_FAILS = 5;
    private static final Duration LOGIN_FAIL_WINDOW = Duration.ofMinutes(15);

    private final SysUserMapper userMapper;
    private final PasswordEncoder passwordEncoder;
    private final JwtService jwtService;
    private final VerificationCodeStore codeStore;
    private final VerificationSender emailSender;
    private final CaptchaService captchaService;
    private final SmsSender smsSender;
    private final int smsDailyLimit;
    private final SecureRandom random = new SecureRandom();

    public AuthService(SysUserMapper userMapper,
                       PasswordEncoder passwordEncoder,
                       JwtService jwtService,
                       VerificationCodeStore codeStore,
                       VerificationSender emailSender,
                       CaptchaService captchaService,
                       SmsSender smsSender,
                       @Value("${app.sms.daily-limit:5}") int smsDailyLimit) {
        this.userMapper = userMapper;
        this.passwordEncoder = passwordEncoder;
        this.jwtService = jwtService;
        this.codeStore = codeStore;
        this.emailSender = emailSender;
        this.captchaService = captchaService;
        this.smsSender = smsSender;
        this.smsDailyLimit = smsDailyLimit;
    }

    public CaptchaResponse newCaptcha() {
        return captchaService.newCaptcha();
    }

    public void sendEmailCode(String email) {
        String normalizedEmail = email == null ? "" : email.trim().toLowerCase(java.util.Locale.ROOT);
        // 与短信对齐：60 秒冷却 + 每日上限，避免被当成免费发信机
        if (codeStore.get("email:cooldown:" + normalizedEmail) != null) {
            throw new BizException(429, "验证码已发送，请 60 秒后再试");
        }
        long sent = codeStore.increment("email:daily:" + normalizedEmail, SMS_DAILY_WINDOW);
        if (sent > 5) {
            throw new BizException(429, "今日邮箱验证码次数已达上限，请明天再试");
        }
        String code = String.format("%06d", random.nextInt(1_000_000));
        emailSender.send(normalizedEmail, code);
        codeStore.put("email:code:" + normalizedEmail, code, EMAIL_CODE_TTL);
        codeStore.put("email:cooldown:" + normalizedEmail, "1", EMAIL_COOLDOWN);
    }

    /**
     * 发送短信验证码：图形码 → 手机号占用检查 → 60s 冷却 → 每日上限 → 发码。
     */
    public void sendSmsCode(String phone, String captchaId, String captchaCode) {
        captchaService.verify(captchaId, captchaCode);

        Long phoneCount = userMapper.selectCount(new LambdaQueryWrapper<SysUser>().eq(SysUser::getPhone, phone));
        if (phoneCount != null && phoneCount > 0) {
            throw new BizException("该手机号已注册，请直接登录");
        }

        if (codeStore.get("sms:cooldown:" + phone) != null) {
            throw new BizException(429, "验证码已发送，请 60 秒后再试");
        }

        long sent = codeStore.increment("sms:daily:" + phone, SMS_DAILY_WINDOW);
        if (sent > smsDailyLimit) {
            throw new BizException(429, "今日验证码次数已达上限，请明天再试");
        }

        String code = String.format("%06d", random.nextInt(1_000_000));
        smsSender.send(phone, code);
        codeStore.put("sms:code:" + phone, code, SMS_CODE_TTL);
        codeStore.put("sms:cooldown:" + phone, "1", SMS_COOLDOWN);
        log.info("sms code sent via {}, phone={}", smsSender.provider(), mask(phone));
    }

    public AuthResponse register(RegisterRequest request) {
        // 手机号格式保留给手机号登录，阻止新账号制造跨字段歧义。
        if (request.username().matches("^1[3-9]\\d{9}$")) {
            throw new BizException(400, "用户名不能使用手机号格式，请填写其他用户名");
        }
        Long conflictingPhone = userMapper.selectCount(new LambdaQueryWrapper<SysUser>()
                .eq(SysUser::getUsername, request.phone()).or().eq(SysUser::getPhone, request.username()));
        if (conflictingPhone != null && conflictingPhone > 0) {
            throw new BizException(409, "用户名或手机号与已有账号标识冲突");
        }
        Long exists = userMapper.selectCount(new LambdaQueryWrapper<SysUser>()
                .eq(SysUser::getUsername, request.username()));
        if (exists != null && exists > 0) {
            throw new BizException("用户名已存在");
        }
        if (request.email() != null && !request.email().isBlank()) {
            Long emailExists = userMapper.selectCount(new LambdaQueryWrapper<SysUser>()
                    .eq(SysUser::getEmail, request.email()));
            if (emailExists != null && emailExists > 0) {
                throw new BizException("邮箱已被注册");
            }
        }
        verifySmsCode(request.phone(), request.smsCode());

        SysUser user = new SysUser();
        user.setUsername(request.username());
        user.setPassword(passwordEncoder.encode(request.password()));
        user.setEmail(request.email() == null || request.email().isBlank() ? null : request.email());
        user.setPhone(request.phone());
        user.setNickname(request.username());
        user.setStatus(1);
        try {
            userMapper.insert(user);
        } catch (DataIntegrityViolationException ex) {
            throw duplicateAccount(request.username(), request.phone());
        }

        String token = jwtService.issue(user.getId(), user.getUsername());
        return new AuthResponse(token, user.getId(), user.getUsername(), user.getNickname());
    }

    /** 用户名或手机号 + 密码登录；同一账号 15 分钟内连续失败 5 次即锁定到窗口结束。 */
    public AuthResponse login(LoginRequest request) {
        String account = request.username().trim();
        String failKey = "login:fail:" + account.toLowerCase(java.util.Locale.ROOT);
        if (failCount(failKey) >= LOGIN_MAX_FAILS) {
            throw new BizException(429, "密码错误次数过多，请 15 分钟后再试");
        }
        // 历史数据可能存在用户名与另一账号手机号相同；按密码唯一匹配，不能 selectOne 抛 500，
        // 更不能任取一条记录登录到错误的账号。
        java.util.List<SysUser> matching = userMapper.selectList(new LambdaQueryWrapper<SysUser>()
                        .eq(SysUser::getUsername, account).or().eq(SysUser::getPhone, account))
                .stream().filter(candidate -> passwordEncoder.matches(request.password(), candidate.getPassword())).toList();
        if (matching.size() > 1) {
            throw new BizException(409, "账号标识存在冲突，请使用其他用户名或手机号登录");
        }
        SysUser user = matching.isEmpty() ? null : matching.get(0);
        if (user == null) {
            long fails = codeStore.increment(failKey, LOGIN_FAIL_WINDOW);
            if (fails >= LOGIN_MAX_FAILS) {
                throw new BizException(429, "密码错误次数过多，请 15 分钟后再试");
            }
            throw new BizException(401, "用户名或密码错误");
        }
        if (user.getStatus() == null || user.getStatus() != 1) {
            throw new BizException(403, "账号已停用");
        }
        codeStore.delete(failKey);
        String token = jwtService.issue(user.getId(), user.getUsername());
        return new AuthResponse(token, user.getId(), user.getUsername(), user.getNickname());
    }

    private int failCount(String key) {
        String raw = codeStore.get(key);
        if (raw == null) {
            return 0;
        }
        try {
            return Integer.parseInt(raw.trim());
        } catch (NumberFormatException ex) {
            return 0;
        }
    }

    public UserProfile profile(Long userId) {
        SysUser user = userMapper.selectById(userId);
        if (user == null) {
            throw new BizException(404, "用户不存在");
        }
        return new UserProfile(user.getId(), user.getUsername(), user.getEmail(), user.getNickname());
    }

    private void verifySmsCode(String phone, String code) {
        String key = "sms:code:" + phone;
        String failKey = "sms:fail:" + phone;
        String expected = codeStore.get(key);
        if (expected == null) {
            throw new BizException("短信验证码已过期，请重新获取");
        }
        if (code == null || !expected.equals(code.trim())) {
            long fails = codeStore.increment(failKey, SMS_CODE_TTL);
            if (fails >= 5) {
                codeStore.delete(key);
                codeStore.delete(failKey);
                throw new BizException("短信验证码错误次数过多，请重新获取");
            }
            throw new BizException("短信验证码错误");
        }
        codeStore.delete(key);
        codeStore.delete(failKey);
    }

    private BizException duplicateAccount(String username, String phone) {
        Long nameCount = userMapper.selectCount(new LambdaQueryWrapper<SysUser>()
                .eq(SysUser::getUsername, username));
        if (nameCount != null && nameCount > 0) {
            return new BizException("用户名已存在");
        }
        Long phoneCount = userMapper.selectCount(new LambdaQueryWrapper<SysUser>()
                .eq(SysUser::getPhone, phone));
        if (phoneCount != null && phoneCount > 0) {
            return new BizException("手机号已被注册");
        }
        return new BizException("账号已存在");
    }

    private static String mask(String phone) {
        if (phone == null || phone.length() < 7) {
            return "***";
        }
        return phone.substring(0, 3) + "****" + phone.substring(phone.length() - 4);
    }
}
