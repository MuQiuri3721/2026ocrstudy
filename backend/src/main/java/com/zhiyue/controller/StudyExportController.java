package com.zhiyue.controller;

import com.zhiyue.common.ApiResponse;
import com.zhiyue.service.AnkiExportService;
import com.zhiyue.service.PracticeSheetService;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.nio.charset.StandardCharsets;
import java.util.Map;

/**
 * Wave 7 学习资产导出：Anki .apkg 记忆卡包与 A4 错题纸质复习卷。
 */
@RestController
@RequestMapping("/api/export")
public class StudyExportController {

    private final AnkiExportService ankiExportService;
    private final PracticeSheetService practiceSheetService;

    public StudyExportController(AnkiExportService ankiExportService,
                                 PracticeSheetService practiceSheetService) {
        this.ankiExportService = ankiExportService;
        this.practiceSheetService = practiceSheetService;
    }

    @GetMapping("/anki/apkg")
    public ResponseEntity<byte[]> ankiApkg(
            @RequestParam(value = "subject", required = false) String subject,
            @RequestParam(value = "taskId", required = false) Long taskId) {
        byte[] body = ankiExportService.buildApkg(subject, taskId);
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_OCTET_STREAM);
        headers.setContentDisposition(ContentDisposition.attachment()
                .filename("zhiyue-anki-deck" + suffix(subject) + ".apkg", StandardCharsets.UTF_8)
                .build());
        return ResponseEntity.ok().headers(headers).body(body);
    }

    @GetMapping("/practice-sheet/preview")
    public ApiResponse<Map<String, Object>> practiceSheetPreview(
            @RequestParam(value = "subject", required = false) String subject,
            @RequestParam(value = "taskId", required = false) Long taskId) {
        return ApiResponse.ok(practiceSheetService.preview(subject, taskId));
    }

    @GetMapping("/practice-sheet/pdf")
    public ResponseEntity<byte[]> practiceSheetPdf(
            @RequestParam(value = "subject", required = false) String subject,
            @RequestParam(value = "taskId", required = false) Long taskId,
            @RequestParam(value = "includeAnswers", defaultValue = "true") boolean includeAnswers) {
        byte[] body = practiceSheetService.pdf(subject, taskId, includeAnswers);
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_PDF);
        headers.setContentDisposition(ContentDisposition.attachment()
                .filename("zhiyue-practice-sheet" + suffix(subject) + ".pdf", StandardCharsets.UTF_8)
                .build());
        return ResponseEntity.ok().headers(headers).body(body);
    }

    private static String suffix(String subject) {
        if (subject == null || subject.isBlank() || "all".equalsIgnoreCase(subject)) {
            return "";
        }
        String sanitized = subject.trim().replaceAll("[^a-zA-Z0-9_-]", "_");
        return sanitized.isEmpty() ? "" : "-" + sanitized;
    }
}
