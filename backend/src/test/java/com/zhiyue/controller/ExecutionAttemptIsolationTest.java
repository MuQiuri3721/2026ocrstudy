package com.zhiyue.controller;

import com.zhiyue.security.JwtService;
import com.zhiyue.service.AiClient;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;

import java.sql.Timestamp;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class ExecutionAttemptIsolationTest {
    @Autowired private MockMvc mockMvc;
    @Autowired private JdbcTemplate jdbc;
    @Autowired private JwtService jwt;
    @MockBean private AiClient ai;
    private String token;

    @BeforeEach
    void setup() {
        for (String table : List.of("review_item", "question_kp", "question_analysis", "variant_question",
                "question", "doc_page", "analysis_result", "parse_task")) {
            jdbc.update("DELETE FROM " + table);
        }
        jdbc.update("""
                INSERT INTO parse_task(id,task_no,trace_id,user_id,subject,status,stage,progress,retry_count,deleted,updated_at)
                VALUES (1,'ATTEMPT','trace',1,'math_high','RETRIEVING','RETRIEVING',50,1,0,?)
                """, Timestamp.valueOf(LocalDateTime.now().minusSeconds(30)));
        token = jwt.issue(1L, "alice");
    }

    private Map<String, Object> remote(int retry) {
        return Map.of("status", "SUCCEEDED", "stage", "SUCCEEDED", "progress", 100, "retryCount", retry,
                "result", Map.of("pages", List.of(Map.of("pageNo", 1)),
                        "questions", List.of(Map.of("qid", "Q1", "stem", "current result", "kpCodes", List.of())),
                        "analyses", List.of(), "variants", List.of()));
    }

    @Test
    void oldRemoteTerminalResultCannotCompleteNewReanalysis() throws Exception {
        when(ai.queryTask(anyString(), anyString())).thenReturn(remote(0));
        mockMvc.perform(get("/api/tasks/1").header("Authorization", "Bearer " + token))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data.status").value("RETRIEVING"));
        assertEquals(0, jdbc.queryForObject("SELECT COUNT(*) FROM question", Integer.class));
    }

    @Test
    void matchingRemoteResultIsPersistedAndCompletesTask() throws Exception {
        when(ai.queryTask(anyString(), anyString())).thenReturn(remote(1));
        mockMvc.perform(get("/api/tasks/1").header("Authorization", "Bearer " + token))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data.status").value("SUCCEEDED"));
        assertEquals("current result", jdbc.queryForObject("SELECT stem FROM question", String.class));
    }

    @Test
    void attemptAdvancedDuringRemoteQueryCannotPersistStaleResult() throws Exception {
        when(ai.queryTask(anyString(), anyString())).thenAnswer(invocation -> {
            jdbc.update("UPDATE parse_task SET retry_count=2 WHERE id=1");
            return remote(1);
        });
        mockMvc.perform(get("/api/tasks/1").header("Authorization", "Bearer " + token))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data.status").value("RETRIEVING"));
        assertEquals(0, jdbc.queryForObject("SELECT COUNT(*) FROM question", Integer.class));
    }
}
