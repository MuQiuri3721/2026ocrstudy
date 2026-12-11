package com.zhiyue.config;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class MybatisPlusConfigTest {

    @Test
    void tenantWhitelistHasExactlySixteenUserTables() {
        assertEquals(16, MybatisPlusConfig.TENANT_TABLES.size());
    }

    @Test
    void userTablesAreListed() {
        assertTrue(MybatisPlusConfig.TENANT_TABLES.contains("file_record"));
        assertTrue(MybatisPlusConfig.TENANT_TABLES.contains("parse_task"));
        assertTrue(MybatisPlusConfig.TENANT_TABLES.contains("review_item"));
        assertTrue(MybatisPlusConfig.TENANT_TABLES.contains("user_study_note"));
        assertTrue(MybatisPlusConfig.TENANT_TABLES.contains("socratic_message"));
        assertTrue(MybatisPlusConfig.TENANT_TABLES.contains("study_plan_checkin"));
        assertTrue(MybatisPlusConfig.TENANT_TABLES.contains("chat_thread"));
        assertTrue(MybatisPlusConfig.TENANT_TABLES.contains("chat_message"));
    }

    @Test
    void publicTablesAreNotListed() {
        assertFalse(MybatisPlusConfig.TENANT_TABLES.contains("sys_user"));
        assertFalse(MybatisPlusConfig.TENANT_TABLES.contains("knowledge_point"));
        assertFalse(MybatisPlusConfig.TENANT_TABLES.contains("kp_chunk"));
        assertFalse(MybatisPlusConfig.TENANT_TABLES.contains("task_dead_letter"));
    }
}
