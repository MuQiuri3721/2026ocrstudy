package com.zhiyue.controller;

import com.zhiyue.security.JwtService;
import org.apache.pdfbox.pdmodel.PDDocument;
import org.apache.pdfbox.pdmodel.PDPage;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class PdfMultiPageUploadTest {

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @Autowired
    private JwtService jwtService;

    private String token;

    @BeforeEach
    void setUp() {
        jdbcTemplate.update("DELETE FROM file_record");
        token = jwtService.issue(1L, "alice");
    }

    @Test
    void threePagePdfIsAcceptedWithPageCount() throws Exception {
        byte[] pdf = buildPdf(3);

        MvcResult result = mockMvc.perform(multipart("/api/files")
                        .file(new MockMultipartFile("file", "paper.pdf", "application/pdf", pdf))
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.code").value(0))
                .andExpect(jsonPath("$.data.pageCount").value(3))
                .andReturn();

        Long fileId = jdbcTemplate.queryForObject(
                "SELECT id FROM file_record ORDER BY id DESC LIMIT 1", Long.class);
        assertEquals("application/pdf", jdbcTemplate.queryForObject(
                "SELECT mime FROM file_record WHERE id=?", String.class, fileId));
        assertEquals("paper.pdf", jdbcTemplate.queryForObject(
                "SELECT original_name FROM file_record WHERE id=?", String.class, fileId));
        assertEquals(3, jdbcTemplate.queryForObject(
                "SELECT page_count FROM file_record WHERE id=?", Integer.class, fileId));
        String body = result.getResponse().getContentAsString(StandardCharsets.UTF_8);
        assertEquals(true, body.contains("\"pageCount\":3"));
    }

    @Test
    void overFiftyPagePdfIsRejected() throws Exception {
        byte[] pdf = buildPdf(51);

        mockMvc.perform(multipart("/api/files")
                        .file(new MockMultipartFile("file", "big.pdf", "application/pdf", pdf))
                        .header("Authorization", "Bearer " + token))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value(400));

        Integer count = jdbcTemplate.queryForObject("SELECT COUNT(*) FROM file_record", Integer.class);
        assertEquals(0, count);
    }

    private byte[] buildPdf(int pages) throws Exception {
        try (PDDocument document = new PDDocument();
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            for (int index = 0; index < pages; index++) {
                document.addPage(new PDPage());
            }
            document.save(output);
            return output.toByteArray();
        }
    }
}
