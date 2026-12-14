package com.zhiyue.service;

import com.zhiyue.common.BizException;

import java.util.Map;
import java.util.Set;

public final class TaskStatusMachine {

    public static final String CREATED = "CREATED";
    public static final String QUEUED = "QUEUED";
    public static final String PARSING = "PARSING";
    public static final String RETRIEVING = "RETRIEVING";
    public static final String GENERATING = "GENERATING";
    public static final String SUCCEEDED = "SUCCEEDED";
    public static final String FAILED = "FAILED";
    public static final String PARTIAL = "PARTIAL";

    public static final Set<String> ALL = Set.of(
            CREATED, QUEUED, PARSING, RETRIEVING, GENERATING, SUCCEEDED, FAILED, PARTIAL);

    private static final Map<String, Set<String>> ALLOWED = Map.of(
            CREATED, Set.of(QUEUED, FAILED),
            QUEUED, Set.of(PARSING, FAILED),
            PARSING, Set.of(RETRIEVING, PARTIAL, FAILED),
            RETRIEVING, Set.of(GENERATING, PARTIAL, FAILED),
            GENERATING, Set.of(SUCCEEDED, PARTIAL, FAILED),
            PARTIAL, Set.of(QUEUED, RETRIEVING, GENERATING, SUCCEEDED, FAILED),
            SUCCEEDED, Set.of(RETRIEVING, FAILED),
            FAILED, Set.of(QUEUED)
    );

    private static final Map<String, Integer> RANK = Map.of(
            CREATED, 0,
            QUEUED, 1,
            PARSING, 2,
            RETRIEVING, 3,
            GENERATING, 4,
            PARTIAL, 5,
            FAILED, 5,
            SUCCEEDED, 6
    );

    private TaskStatusMachine() {
    }

    public static boolean canTransit(String from, String to) {
        if (from == null || to == null) {
            return false;
        }
        return ALLOWED.getOrDefault(from, Set.of()).contains(to);
    }

    public static void assertTransit(String from, String to) {
        if (!canTransit(from, to)) {
            throw new BizException("非法状态迁移: " + from + " -> " + to);
        }
    }

    public static int rank(String status) {
        return RANK.getOrDefault(status, -1);
    }
}
