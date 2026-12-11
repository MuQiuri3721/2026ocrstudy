package com.zhiyue.controller;

import com.zhiyue.security.JwtService;
import com.zhiyue.service.AiClient;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;

import java.util.HashMap;
import java.util.List;
import java.util.Map;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyMap;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class ChatHistoryAndPersistenceTest {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @Autowired
    private JwtService jwtService;

    @MockBean
    private AiClient aiClient;

    private String token;

    @BeforeEach
    void setUp() {
        token = jwtService.issue(1L, "alice");
        jdbcTemplate.update("DELETE FROM chat_message");
        jdbcTemplate.update("DELETE FROM chat_thread");
        Map<String, Object> reply = new HashMap<>();
        reply.put("reply", "先判断洛伦兹力方向，再回到圆周运动条件。");
        reply.put("mode", "socratic");
        reply.put("citations", List.of("CHK-PHY-01"));
        reply.put("model", "mock-test");
        reply.put("grounded", true);
        when(aiClient.chat(anyMap(), any())).thenReturn(reply);
    }

    @Test
    void createListRenameAndDeleteThread() throws Exception {
        String created = mockMvc.perform(post("/api/chat/threads")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"mode\":\"socratic\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.title").value("新对话"))
                .andReturn().getResponse().getContentAsString();
        long id = Long.parseLong(created.replaceAll(".*\"id\":(\\d+).*", "$1"));

        mockMvc.perform(patch("/api/chat/threads/" + id)
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"title\":\"磁场圆周运动\",\"mode\":\"direct\"}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.title").value("磁场圆周运动"))
                .andExpect(jsonPath("$.data.mode").value("direct"));

        mockMvc.perform(get("/api/chat/threads")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.length()").value(1));

        mockMvc.perform(delete("/api/chat/threads/" + id)
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.deleted").value(1));

        mockMvc.perform(get("/api/chat/threads")
                        .header("Authorization", "Bearer " + token))
                .andExpect(jsonPath("$.data.length()").value(0));
    }

    @Test
    void chatPersistsUserAndAssistantMessages() throws Exception {
        String created = mockMvc.perform(post("/api/chat/threads")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"mode\":\"socratic\"}"))
                .andReturn().getResponse().getContentAsString();
        long id = Long.parseLong(created.replaceAll(".*\"id\":(\\d+).*", "$1"));

        mockMvc.perform(post("/api/chat")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"threadId\":" + id + ",\"mode\":\"socratic\",\"subject\":\"physics_high\","
                                + "\"messages\":[{\"role\":\"user\",\"content\":\"怎么判断洛伦兹力的方向？\"}]}"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.threadId").value(id))
                .andExpect(jsonPath("$.data.reply").isNotEmpty());

        mockMvc.perform(get("/api/chat/threads/" + id + "/messages")
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.length()").value(2))
                .andExpect(jsonPath("$.data[0].role").value("user"))
                .andExpect(jsonPath("$.data[1].role").value("assistant"))
                .andExpect(jsonPath("$.data[1].citations[0]").value("CHK-PHY-01"));

        mockMvc.perform(get("/api/chat/threads")
                        .header("Authorization", "Bearer " + token))
                .andExpect(jsonPath("$.data[0].title").value("怎么判断洛伦兹力的方向？"));
    }

    @Test
    void threadIsIsolatedBetweenUsers() throws Exception {
        String created = mockMvc.perform(post("/api/chat/threads")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"mode\":\"socratic\"}"))
                .andReturn().getResponse().getContentAsString();
        long id = Long.parseLong(created.replaceAll(".*\"id\":(\\d+).*", "$1"));
        String other = jwtService.issue(2L, "bob");

        mockMvc.perform(get("/api/chat/threads")
                        .header("Authorization", "Bearer " + other))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.length()").value(0));

        mockMvc.perform(get("/api/chat/threads/" + id + "/messages")
                        .header("Authorization", "Bearer " + other))
                .andExpect(status().isNotFound());

        mockMvc.perform(delete("/api/chat/threads/" + id)
                        .header("Authorization", "Bearer " + other))
                .andExpect(status().isNotFound());
    }
}
