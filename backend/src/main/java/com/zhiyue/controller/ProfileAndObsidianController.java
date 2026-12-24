package com.zhiyue.controller;

import com.zhiyue.common.ApiResponse;
import com.zhiyue.common.BizException;
import com.zhiyue.service.LearnerProfileService;
import com.zhiyue.service.ObsidianVaultService;
import org.springframework.http.ContentDisposition;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 个人认知画像、7 日提分攻坚处方与 Obsidian 双链知识库导出控制器。
 */
@RestController
@RequestMapping("/api")
public class ProfileAndObsidianController {

    private final LearnerProfileService profileService;
    private final ObsidianVaultService obsidianVaultService;

    public ProfileAndObsidianController(LearnerProfileService profileService,
                                        ObsidianVaultService obsidianVaultService) {
        this.profileService = profileService;
        this.obsidianVaultService = obsidianVaultService;
    }

    @GetMapping("/profile/overview")
    public ApiResponse<Map<String, Object>> profileOverview(
            @RequestParam(value = "subject", required = false) String subject) {
        return ApiResponse.ok(profileService.overview(subject));
    }

    @PostMapping("/profile/plan/checkin")
    public ApiResponse<Map<String, Object>> planCheckin(
            @RequestBody(required = false) Map<String, Object> body) {
        String subject = body == null || body.get("subject") == null
                ? null : String.valueOf(body.get("subject"));
        Integer planDay = body != null && body.get("planDay") instanceof Number number
                ? number.intValue() : null;
        Boolean checked = body != null && body.get("checked") instanceof Boolean flag
                ? flag : Boolean.FALSE;
        String note = body == null || body.get("note") == null ? null : String.valueOf(body.get("note"));
        return ApiResponse.ok(profileService.checkin(subject, planDay, checked, note));
    }

    @GetMapping("/export/obsidian/preview")
    public ApiResponse<Map<String, Object>> obsidianPreview(
            @RequestParam(value = "subject", required = false) String subject,
            @RequestParam(value = "taskId", required = false) Long taskId) {
        return ApiResponse.ok(obsidianVaultService.buildPreview(subject, taskId));
    }

    @PostMapping("/export/obsidian/merge")
    public ApiResponse<Map<String, Object>> obsidianMerge(
            @RequestBody(required = false) Map<String, String> body) {
        String fresh = body == null ? null : body.get("freshContent");
        if (fresh == null || fresh.isBlank()) {
            throw new BizException(400, "freshContent 不能为空");
        }
        String existing = body.get("existingContent");
        String merged = ObsidianVaultService.mergePreservingUserNotes(existing, fresh);

        Map<String, Object> data = new LinkedHashMap<>();
        data.put("mergedContent", merged);
        data.put("preservedUserNotes", ObsidianVaultService.hasUserNotes(existing));
        data.put("bytes", merged.getBytes(StandardCharsets.UTF_8).length);
        return ApiResponse.ok(data);
    }

    @GetMapping("/export/obsidian/graph")
    public ApiResponse<Map<String, Object>> obsidianGraph(
            @RequestParam(value = "subject", required = false) String subject) {
        return ApiResponse.ok(obsidianVaultService.buildGraph(subject));
    }

    @PostMapping("/export/obsidian/sync-local")
    public ApiResponse<Map<String, Object>> obsidianSyncLocal(
            @RequestBody(required = false) Map<String, Object> body) {
        if (body == null) {
            throw new BizException(400, "请求体不能为空");
        }
        String vaultDirName = body.get("vaultDirName") == null
                ? null : String.valueOf(body.get("vaultDirName"));
        String subject = body.get("subject") == null ? null : String.valueOf(body.get("subject"));
        Long taskId = body.get("taskId") instanceof Number number ? number.longValue() : null;
        return ApiResponse.ok(obsidianVaultService.syncLocal(vaultDirName, subject, taskId));
    }

    @PostMapping("/export/obsidian/import-notes")
    public ApiResponse<Map<String, Object>> obsidianImportNotes(
            @RequestBody(required = false) Map<String, Object> body) {
        return ApiResponse.ok(obsidianVaultService.importNotes(body == null ? Map.of() : body));
    }

    @GetMapping("/notes")
    public ApiResponse<List<Map<String, Object>>> notes(
            @RequestParam(value = "kpCode", required = false) String kpCode,
            @RequestParam(value = "questionId", required = false) Long questionId) {
        return ApiResponse.ok(obsidianVaultService.listNotes(kpCode, questionId));
    }

    @GetMapping("/export/obsidian/vault")
    public ResponseEntity<byte[]> obsidianVaultZip(
            @RequestParam(value = "subject", required = false) String subject,
            @RequestParam(value = "taskId", required = false) Long taskId) {
        byte[] zipBytes = obsidianVaultService.buildZip(subject, taskId);
        String sanitized = (subject != null && !subject.isBlank() && !"all".equalsIgnoreCase(subject))
                ? subject.trim().replaceAll("[^a-zA-Z0-9_-]", "_")
                : "";
        String suffix = sanitized.isEmpty() ? "" : "-" + sanitized;
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.parseMediaType("application/zip"));
        headers.setContentDisposition(ContentDisposition.attachment()
                .filename("zhiyue-obsidian-vault" + suffix + ".zip", StandardCharsets.UTF_8)
                .build());
        return ResponseEntity.ok().headers(headers).body(zipBytes);
    }
}
