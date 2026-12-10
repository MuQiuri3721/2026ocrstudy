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
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;

import java.security.SecureRandom;
import java.time.Duration;
import java.util.UUID;

@Service
public class AuthService {

    private static final Duration CAPTCHA_TTL = Duration.ofMinutes(5);
    private static final Duration EMAIL_CODE_TTL = Duration.ofMinutes(10);

    private final SysUserMapper userMapper;
    private final PasswordEncoder passwordEncoder;
    private final JwtService jwtService;
    private final VerificationCodeStore codeStore;
    private final VerificationSender verificationSender;
    private final SecureRandom random = new SecureRandom();

    public AuthService(SysUserMapper userMapper,
                       PasswordEncoder passwordEncoder,
                       JwtService jwtService,
                       VerificationCodeStore codeStore,
                       VerificationSender verificationSender) {
        this.userMapper = userMapper;
        this.passwordEncoder = passwordEncoder;
        this.jwtService = jwtService;
        this.codeStore = codeStore;
        this.verificationSender = verificationSender;
    }

    public CaptchaResponse newCaptcha() {
        int a = random.nextInt(9) + 1;
        int b = random.nextInt(9) + 1;
        String id = UUID.randomUUID().toString().replace("-", "");
        codeStore.put("captcha:" + id, String.valueOf(a + b), CAPTCHA_TTL);
        return new CaptchaResponse(id, a + " + " + b + " = ?");
    }

    public void sendEmailCode(String email) {
        String code = String.format("%06d", random.nextInt(1_000_000));
        codeStore.put("email:code:" + email, code, EMAIL_CODE_TTL);
        verificationSender.send(email, code);
    }

    public AuthResponse register(RegisterRequest request) {
        verifyCaptcha(request.captchaId(), request.captchaCode());
        verifyEmailCode(request.email(), request.emailCode());

        Long exists = userMapper.selectCount(new LambdaQueryWrapper<SysUser>()
                .eq(SysUser::getUsername, request.username()));
        if (exists != null && exists > 0) {
            throw new BizException("用户名已存在");
        }
        Long emailExists = userMapper.selectCount(new LambdaQueryWrapper<SysUser>()
                .eq(SysUser::getEmail, request.email()));
        if (emailExists != null && emailExists > 0) {
            throw new BizException("邮箱已被注册");
        }

        SysUser user = new SysUser();
        user.setUsername(request.username());
        user.setPassword(passwordEncoder.encode(request.password()));
        user.setEmail(request.email());
        user.setNickname(request.username());
        user.setStatus(1);
        try {
            userMapper.insert(user);
        } catch (DataIntegrityViolationException ex) {
            throw duplicateAccount(request.username(), request.email());
        }

        String token = jwtService.issue(user.getId(), user.getUsername());
        return new AuthResponse(token, user.getId(), user.getUsername(), user.getNickname());
    }

    public AuthResponse login(LoginRequest request) {
        SysUser user = userMapper.selectOne(new LambdaQueryWrapper<SysUser>()
                .eq(SysUser::getUsername, request.username()));
        if (user == null || !passwordEncoder.matches(request.password(), user.getPassword())) {
            throw new BizException(401, "用户名或密码错误");
        }
        if (user.getStatus() == null || user.getStatus() != 1) {
            throw new BizException(403, "账号已停用");
        }
        String token = jwtService.issue(user.getId(), user.getUsername());
        return new AuthResponse(token, user.getId(), user.getUsername(), user.getNickname());
    }

    public UserProfile profile(Long userId) {
        SysUser user = userMapper.selectById(userId);
        if (user == null) {
            throw new BizException(404, "用户不存在");
        }
        return new UserProfile(user.getId(), user.getUsername(), user.getEmail(), user.getNickname());
    }

    private void verifyCaptcha(String captchaId, String captchaCode) {
        String key = "captcha:" + captchaId;
        String expected = codeStore.get(key);
        if (expected == null) {
            throw new BizException("验证码已过期");
        }
        if (!expected.equals(captchaCode.trim())) {
            throw new BizException("图形验证码错误");
        }
        codeStore.delete(key);
    }

    private void verifyEmailCode(String email, String code) {
        String key = "email:code:" + email;
        String expected = codeStore.get(key);
        if (expected == null) {
            throw new BizException("邮箱验证码已过期");
        }
        if (!expected.equals(code.trim())) {
            throw new BizException("邮箱验证码错误");
        }
        codeStore.delete(key);
    }

    private BizException duplicateAccount(String username, String email) {
        Long nameCount = userMapper.selectCount(new LambdaQueryWrapper<SysUser>()
                .eq(SysUser::getUsername, username));
        if (nameCount != null && nameCount > 0) {
            return new BizException("用户名已存在");
        }
        Long emailCount = userMapper.selectCount(new LambdaQueryWrapper<SysUser>()
                .eq(SysUser::getEmail, email));
        if (emailCount != null && emailCount > 0) {
            return new BizException("邮箱已被注册");
        }
        return new BizException("账号已存在");
    }
}
