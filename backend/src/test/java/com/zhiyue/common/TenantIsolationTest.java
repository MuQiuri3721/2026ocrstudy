package com.zhiyue.common;

import com.zhiyue.entity.FileRecord;
import com.zhiyue.mapper.FileRecordMapper;
import com.zhiyue.mapper.KnowledgePointMapper;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest
@ActiveProfiles("test")
class TenantIsolationTest {

    @Autowired
    private FileRecordMapper fileRecordMapper;

    @Autowired
    private KnowledgePointMapper knowledgePointMapper;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @BeforeEach
    void setUp() {
        jdbcTemplate.update("DELETE FROM file_record");
        jdbcTemplate.update("DELETE FROM knowledge_point");
        jdbcTemplate.update("INSERT INTO file_record(user_id, original_name, storage_path, sha256) VALUES (1,'a','2026-12/a.jpg','h1')");
        jdbcTemplate.update("INSERT INTO file_record(user_id, original_name, storage_path, sha256) VALUES (2,'b','2026-12/b.jpg','h2')");
        jdbcTemplate.update("INSERT INTO knowledge_point(code, subject, name) VALUES ('KP-1','math_high','函数')");
        jdbcTemplate.update("INSERT INTO knowledge_point(code, subject, name) VALUES ('KP-2','math_high','导数')");
    }

    @AfterEach
    void tearDown() {
        UserContext.clear();
    }

    @Test
    void userTableIsFilteredByCurrentUser() {
        UserContext.set(1L, "u1");
        List<FileRecord> rows = fileRecordMapper.selectList(null);
        assertEquals(1, rows.size());
        assertEquals(1L, rows.get(0).getUserId());
    }

    @Test
    void publicTableIsNotFiltered() {
        UserContext.set(1L, "u1");
        assertEquals(2, knowledgePointMapper.selectList(null).size());
    }

    @Test
    void ignoreTenantBypassesUserFilter() {
        UserContext.set(1L, "u1");
        Long total = UserContext.ignoreTenant(() -> fileRecordMapper.selectCount(null));
        assertEquals(2L, total);
    }
}
