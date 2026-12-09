package com.zhiyue.config;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class MybatisPlusConfigTest {

    @Test
    void tenantWhitelistHasExactlyElevenUserTables() {
        assertEquals(11, MybatisPlusConfig.TENANT_TABLES.size());
    }

    @Test
    void userTablesAreListed() {
        assertTrue(MybatisPlusConfig.TENANT_TABLES.contains("file_record"));
        assertTrue(MybatisPlusConfig.TENANT_TABLES.contains("parse_task"));
        assertTrue(MybatisPlusConfig.TENANT_TABLES.contains("review_item"));
    }

    @Test
    void publicTablesAreNotListed() {
        assertFalse(MybatisPlusConfig.TENANT_TABLES.contains("sys_user"));
        assertFalse(MybatisPlusConfig.TENANT_TABLES.contains("knowledge_point"));
        assertFalse(MybatisPlusConfig.TENANT_TABLES.contains("kp_chunk"));
        assertFalse(MybatisPlusConfig.TENANT_TABLES.contains("task_dead_letter"));
    }
}
