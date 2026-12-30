package com.zhiyue.controller;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.zhiyue.common.ApiResponse;
import com.zhiyue.common.BizException;
import com.zhiyue.common.UserContext;
import com.zhiyue.entity.FileRecord;
import com.zhiyue.entity.UserStudyNote;
import com.zhiyue.mapper.UserStudyNoteMapper;
import com.zhiyue.service.AiClient;
import com.zhiyue.service.StorageService;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;

import java.time.LocalDateTime;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.regex.Pattern;

/**
 * 手写笔记识别：上传一张笔记照片，返回结构化 Markdown（公式为 LaTeX）。
 * 识别本身在 AI 服务侧完成（分块 + 失控护栏 + 选项校验），这里只负责存取与转发。
 */
@RestController
@RequestMapping("/api/notes")
public class NoteController {

    private final StorageService storageService;
    private final AiClient aiClient;
    private final UserStudyNoteMapper noteMapper;

    public NoteController(StorageService storageService, AiClient aiClient, UserStudyNoteMapper noteMapper) {
        this.storageService = storageService;
        this.aiClient = aiClient;
        this.noteMapper = noteMapper;
    }

    @PostMapping("/ocr")
    @SuppressWarnings("unchecked")
    public ApiResponse<Map<String, Object>> ocr(@RequestParam("file") MultipartFile file,
                                                @RequestParam(value = "segments", defaultValue = "2") int segments) {
        Long userId = UserContext.getUserId();
        if (userId == null) {
            throw new BizException(401, "未登录");
        }
        FileRecord record = storageService.save(userId, file);
        Map<String, Object> payload = new LinkedHashMap<>();
        // AI 服务以 data 目录为根，storagePath 形如 2026-12/xxx.jpg，可直接解析
        payload.put("filePath", record.getStoragePath());
        payload.put("segments", Math.max(1, Math.min(4, segments)));

        Map<String, Object> response = aiClient.ocrNote(payload, "note-" + record.getId());
        Map<String, Object> data = response != null && response.get("data") instanceof Map
                ? (Map<String, Object>) response.get("data")
                : Map.of();

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("fileId", record.getId());
        result.put("fileName", record.getOriginalName());
        result.put("markdown", Objects.toString(data.get("markdown"), ""));
        result.put("stats", data.getOrDefault("stats", Map.of()));
        result.put("warnings", data.getOrDefault("warnings", List.of()));
        return ApiResponse.ok(result);
    }

    private static final Pattern WATERMARK_LINE_RE = Pattern.compile(
            "(?i)(https?://|t\\.me/|telegram\\s*:|www\\.|@[a-z0-9_]{3,}|扫描全能王|camscanner|微信|公众号|qq群)");

    private static String extractCleanTitle(String markdown) {
        if (markdown == null || markdown.isBlank()) {
            return "手写笔记";
        }
        String[] lines = markdown.split("\\R");
        String first = lines[0].replaceAll("^#+\\s*", "")
                .replaceAll("\\$[^$]*\\$", "")
                .replaceAll("[*_`~\\[\\]]", "")
                .replaceAll("\\s+", " ")
                .trim();
        if (first.isEmpty()) {
            return "手写笔记";
        }
        if (!WATERMARK_LINE_RE.matcher(first).find()) {
            return first.substring(0, Math.min(24, first.length()));
        }
        for (int i = 1; i < lines.length; i++) {
            String line = lines[i].replaceAll("^#+\\s*", "")
                    .replaceAll("\\$[^$]*\\$", "")
                    .replaceAll("[*_`~\\[\\]]", "")
                    .replaceAll("\\s+", " ")
                    .trim();
            if (line.length() < 2 || WATERMARK_LINE_RE.matcher(line).find()) {
                continue;
            }
            return line.substring(0, Math.min(24, line.length()));
        }
        return "手写笔记";
    }

    /** 把识别结果存入知识库（user_study_note），可在“我的复盘批注”与 Obsidian 导出中看到。 */
    @PostMapping
    public ApiResponse<Map<String, Object>> save(@RequestBody Map<String, Object> payload) {
        Long userId = UserContext.getUserId();
        if (userId == null) {
            throw new BizException(401, "未登录");
        }
        String markdown = Objects.toString(payload.get("markdown"), "").trim();
        if (markdown.isEmpty()) {
            throw new BizException("识别内容为空，无法保存");
        }
        String title = Objects.toString(payload.get("title"), "").trim();
        if (title.isEmpty() || WATERMARK_LINE_RE.matcher(title).find()) {
            title = extractCleanTitle(markdown);
        } else if (title.length() > 255) {
            title = title.substring(0, 255);
        }
        Long fileId = payload.get("fileId") instanceof Number number ? number.longValue() : null;
        String noteKey = "note-" + (fileId != null ? fileId : System.currentTimeMillis());
        LocalDateTime now = LocalDateTime.now();

        UserStudyNote note = noteMapper.selectOne(new LambdaQueryWrapper<UserStudyNote>()
                .eq(UserStudyNote::getNoteKey, noteKey));
        if (note != null) {
            note.setTitle(title);
            note.setContent(markdown);
            note.setUpdatedAt(now);
            noteMapper.updateById(note);
        } else {
            note = new UserStudyNote();
            note.setUserId(userId);
            note.setNoteKey(noteKey);
            note.setTitle(title);
            note.setContent(markdown);
            note.setSource("handwritten-note");
            note.setCreatedAt(now);
            note.setUpdatedAt(now);
            try {
                noteMapper.insert(note);
            } catch (DuplicateKeyException ex) {
                UserStudyNote existing = noteMapper.selectOne(new LambdaQueryWrapper<UserStudyNote>()
                        .eq(UserStudyNote::getNoteKey, noteKey));
                if (existing == null) {
                    throw ex;
                }
                existing.setTitle(title);
                existing.setContent(markdown);
                existing.setUpdatedAt(now);
                noteMapper.updateById(existing);
                note = existing;
            }
        }

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("id", note.getId());
        result.put("title", note.getTitle());
        return ApiResponse.ok(result);
    }

    /** 删除单条用户手写/复盘笔记（租户隔离，仅允许删本人记录）。 */
    @DeleteMapping("/{id}")
    public ApiResponse<Map<String, Object>> delete(@PathVariable("id") Long id) {
        Long userId = UserContext.getUserId();
        if (userId == null) {
            throw new BizException(401, "未登录");
        }
        int deleted = noteMapper.delete(new LambdaQueryWrapper<UserStudyNote>()
                .eq(UserStudyNote::getId, id)
                .eq(UserStudyNote::getUserId, userId));
        if (deleted == 0) {
            throw new BizException(404, "笔记不存在或已删除");
        }
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("deleted", true);
        result.put("id", id);
        return ApiResponse.ok(result);
    }
}
