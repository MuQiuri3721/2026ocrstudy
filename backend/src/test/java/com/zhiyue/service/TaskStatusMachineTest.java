package com.zhiyue.service;

import com.zhiyue.common.BizException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class TaskStatusMachineTest {

    @Test
    void hasExactlyEightStates() {
        assertTrue(TaskStatusMachine.ALL.size() == 8);
    }

    @Test
    void allowsHappyPath() {
        assertTrue(TaskStatusMachine.canTransit(TaskStatusMachine.CREATED, TaskStatusMachine.QUEUED));
        assertTrue(TaskStatusMachine.canTransit(TaskStatusMachine.QUEUED, TaskStatusMachine.PARSING));
        assertTrue(TaskStatusMachine.canTransit(TaskStatusMachine.PARSING, TaskStatusMachine.RETRIEVING));
        assertTrue(TaskStatusMachine.canTransit(TaskStatusMachine.RETRIEVING, TaskStatusMachine.GENERATING));
        assertTrue(TaskStatusMachine.canTransit(TaskStatusMachine.GENERATING, TaskStatusMachine.SUCCEEDED));
    }

    @Test
    void allowsPartialAndRetryPaths() {
        assertTrue(TaskStatusMachine.canTransit(TaskStatusMachine.PARSING, TaskStatusMachine.PARTIAL));
        assertTrue(TaskStatusMachine.canTransit(TaskStatusMachine.PARTIAL, TaskStatusMachine.RETRIEVING));
        assertTrue(TaskStatusMachine.canTransit(TaskStatusMachine.FAILED, TaskStatusMachine.QUEUED));
        assertTrue(TaskStatusMachine.canTransit(TaskStatusMachine.SUCCEEDED, TaskStatusMachine.RETRIEVING));
    }

    @Test
    void rejectsIllegalTransitions() {
        assertFalse(TaskStatusMachine.canTransit(TaskStatusMachine.CREATED, TaskStatusMachine.SUCCEEDED));
        assertFalse(TaskStatusMachine.canTransit(TaskStatusMachine.SUCCEEDED, TaskStatusMachine.PARSING));
        assertFalse(TaskStatusMachine.canTransit(TaskStatusMachine.QUEUED, TaskStatusMachine.CREATED));
        assertThrows(Exception.class,
                () -> TaskStatusMachine.assertTransit(TaskStatusMachine.CREATED, TaskStatusMachine.GENERATING));
    }

    @Test
    void validatesPageRange() {
        assertEquals("1-4", TaskService.normalizeAndValidatePageRange("1-4"));
        assertEquals("1,3", TaskService.normalizeAndValidatePageRange("1，3"));
        assertEquals("1-2", TaskService.normalizeAndValidatePageRange("1–2"));
        assertEquals("1-10", TaskService.normalizeAndValidatePageRange("  "));
        assertThrows(BizException.class, () -> TaskService.normalizeAndValidatePageRange("0-99"));
        assertThrows(BizException.class, () -> TaskService.normalizeAndValidatePageRange("abc"));
        assertThrows(BizException.class, () -> TaskService.normalizeAndValidatePageRange("5-2"));
    }
}
