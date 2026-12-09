package com.zhiyue.common;

import java.util.function.Supplier;

public final class UserContext {

    private static final ThreadLocal<Long> USER_ID = new ThreadLocal<>();
    private static final ThreadLocal<String> USERNAME = new ThreadLocal<>();
    private static final ThreadLocal<Boolean> IGNORE_TENANT = new ThreadLocal<>();

    private UserContext() {
    }

    public static void set(Long userId, String username) {
        USER_ID.set(userId);
        USERNAME.set(username);
    }

    public static Long getUserId() {
        return USER_ID.get();
    }

    public static String getUsername() {
        return USERNAME.get();
    }

    public static boolean isTenantIgnored() {
        return Boolean.TRUE.equals(IGNORE_TENANT.get());
    }

    /**
     * 在可控范围内跳过 user_id 自动注入，仅用于内部回调、定时任务等无用户上下文的场景。
     * 调用方必须自行保证查询条件正确。
     */
    public static <T> T ignoreTenant(Supplier<T> action) {
        Boolean previous = IGNORE_TENANT.get();
        IGNORE_TENANT.set(Boolean.TRUE);
        try {
            return action.get();
        } finally {
            if (previous == null) {
                IGNORE_TENANT.remove();
            } else {
                IGNORE_TENANT.set(previous);
            }
        }
    }

    public static void ignoreTenant(Runnable action) {
        ignoreTenant(() -> {
            action.run();
            return null;
        });
    }

    public static void clear() {
        USER_ID.remove();
        USERNAME.remove();
        IGNORE_TENANT.remove();
    }
}
