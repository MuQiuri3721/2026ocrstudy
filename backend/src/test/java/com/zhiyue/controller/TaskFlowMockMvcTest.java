package com.zhiyue.controller;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.zhiyue.security.JwtService;
import com.zhiyue.service.AiClient;
import com.zhiyue.service.VerificationCodeStore;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.SpyBean;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import javax.imageio.ImageIO;
import java.awt.image.BufferedImage;
import java.io.ByteArrayOutputStream;
import java.util.Map;
import java.util.concurrent.ThreadLocalRandom;

import static org.mockito.ArgumentMatchers.anyMap;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doNothing;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class TaskFlowMockMvcTest {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private ObjectMapper objectMapper;

    @Autowired
    private JwtService jwtService;

    @Autowired
    private VerificationCodeStore codeStore;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @SpyBean
    private AiClient aiClient;

    private String token;

    @BeforeEach
    void setUp() throws Exception {
        doNothing().when(aiClient).submit(anyMap(), anyString());
        jdbcTemplate.update("DELETE FROM sys_user");

        MvcResult captcha = mockMvc.perform(post("/api/auth/captcha"))
                .andExpect(status().isOk()).andReturn();
        JsonNode captchaData = objectMapper.readTree(captcha.getResponse().getContentAsString()).path("data");
        String captchaId = captchaData.path("captchaId").asText();
        String captchaCode = codeStore.get("captcha:" + captchaId);

        String email = "student@example.com";
        // 每个用例用独立手机号：短信发送有 60 秒冷却与每日上限，复用同一号码会被限流
        String phone = "1390013" + String.format("%04d", ThreadLocalRandom.current().nextInt(10000));
        mockMvc.perform(post("/api/auth/code/sms")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(objectMapper.writeValueAsString(Map.of(
                                "phone", phone,
                                "captchaId", captchaId,
                                "captchaCode", captchaCode))))
                .andExpect(status().isOk());
        String smsCode = codeStore.get("sms:code:" + phone);

        String registerBody = objectMapper.writeValueAsString(Map.of(
                "username", "alice",
                "password", "password123",
                "email", email,
                "phone", phone,
                "smsCode", smsCode));
        MvcResult registered = mockMvc.perform(post("/api/auth/register")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(registerBody))
                .andExpect(status().isOk()).andReturn();
        token = objectMapper.readTree(registered.getResponse().getContentAsString())
                .path("data").path("token").asText();
    }

    @Test
    void unauthenticatedRequestIsRejected() throws Exception {
        mockMvc.perform(get("/api/tasks")).andExpect(status().isUnauthorized());
    }

    @Test
    void magicNumberMismatchIsRejected() throws Exception {
        MockMultipartFile fake = new MockMultipartFile("file", "note.txt", "text/plain", "hello".getBytes());
        mockMvc.perform(multipart("/api/files").file(fake).header("Authorization", "Bearer " + token))
                .andExpect(status().isBadRequest());
    }

    @Test
    void uploadCreateDetailAndRetryGuard() throws Exception {
        long fileId = uploadPng();

        String createBody = objectMapper.writeValueAsString(Map.of(
                "fileId", fileId, "subject", "math_high", "pageRange", "1-2"));
        MvcResult created = mockMvc.perform(post("/api/tasks")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(createBody))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.status").value("QUEUED"))
                .andReturn();
        long taskId = objectMapper.readTree(created.getResponse().getContentAsString())
                .path("data").path("id").asLong();

        mockMvc.perform(get("/api/tasks/" + taskId).header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.data.taskNo").isNotEmpty())
                .andExpect(jsonPath("$.data.pages").isArray());

        mockMvc.perform(post("/api/tasks/" + taskId + "/retry").header("Authorization", "Bearer " + token))
                .andExpect(status().isBadRequest());
    }

    @Test
    void otherUserCannotReadTask() throws Exception {
        long fileId = uploadPng();
        String createBody = objectMapper.writeValueAsString(Map.of(
                "fileId", fileId, "subject", "math_high", "pageRange", "1-2"));
        MvcResult created = mockMvc.perform(post("/api/tasks")
                        .header("Authorization", "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(createBody))
                .andExpect(status().isOk()).andReturn();
        long taskId = objectMapper.readTree(created.getResponse().getContentAsString())
                .path("data").path("id").asLong();

        String intruder = jwtService.issue(999L, "intruder");
        mockMvc.perform(get("/api/tasks/" + taskId).header("Authorization", "Bearer " + intruder))
                .andExpect(status().isNotFound());
    }

    private long uploadPng() throws Exception {
        BufferedImage image = new BufferedImage(24, 24, BufferedImage.TYPE_INT_RGB);
        ByteArrayOutputStream buffer = new ByteArrayOutputStream();
        ImageIO.write(image, "png", buffer);
        MockMultipartFile png = new MockMultipartFile("file", "paper.png", "image/png", buffer.toByteArray());

        MvcResult uploaded = mockMvc.perform(multipart("/api/files").file(png)
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk()).andReturn();
        return objectMapper.readTree(uploaded.getResponse().getContentAsString())
                .path("data").path("fileId").asLong();
    }
}
