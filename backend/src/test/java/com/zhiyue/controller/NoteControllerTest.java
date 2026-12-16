package com.zhiyue.controller;

import com.zhiyue.common.ApiResponse;
import com.zhiyue.common.BizException;
import com.zhiyue.common.UserContext;
import com.zhiyue.entity.FileRecord;
import com.zhiyue.entity.UserStudyNote;
import com.zhiyue.mapper.UserStudyNoteMapper;
import com.zhiyue.service.AiClient;
import com.zhiyue.service.StorageService;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.mockito.Mockito;
import org.springframework.web.multipart.MultipartFile;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyMap;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class NoteControllerTest {

    private final StorageService storageService = Mockito.mock(StorageService.class);
    private final AiClient aiClient = Mockito.mock(AiClient.class);
    private final UserStudyNoteMapper noteMapper = Mockito.mock(UserStudyNoteMapper.class);
    private final NoteController controller = new NoteController(storageService, aiClient, noteMapper);

    @BeforeEach
    void setUp() {
        UserContext.set(1L, "alice");
    }

    @AfterEach
    void tearDown() {
        UserContext.clear();
    }

    private FileRecord savedRecord() {
        FileRecord record = new FileRecord();
        record.setId(9L);
        record.setOriginalName("note.jpg");
        record.setStoragePath("2026-12/note.jpg");
        return record;
    }

    @Test
    @SuppressWarnings("unchecked")
    void ocrReturnsMarkdownAndClampsSegments() {
        MultipartFile file = Mockito.mock(MultipartFile.class);
        when(storageService.save(eq(1L), any(MultipartFile.class))).thenReturn(savedRecord());
        when(aiClient.ocrNote(anyMap(), eq("note-9"))).thenReturn(Map.of("data", Map.of(
                "markdown", "# 标题\n正文",
                "stats", Map.of("segments", 2),
                "warnings", List.of("低置信"))));

        ApiResponse<Map<String, Object>> resp = controller.ocr(file, 99);

        assertEquals(0, resp.code());
        assertEquals(9L, resp.data().get("fileId"));
        assertEquals("note.jpg", resp.data().get("fileName"));
        assertEquals("# 标题\n正文", resp.data().get("markdown"));
        assertEquals(List.of("低置信"), resp.data().get("warnings"));
        ArgumentCaptor<Map<String, Object>> payload = ArgumentCaptor.forClass(Map.class);
        verify(aiClient).ocrNote(payload.capture(), eq("note-9"));
        assertEquals("2026-12/note.jpg", payload.getValue().get("filePath"));
        assertEquals(4, payload.getValue().get("segments"));
    }

    @Test
    void ocrHandlesNullAiResponseAndMinSegments() {
        MultipartFile file = Mockito.mock(MultipartFile.class);
        when(storageService.save(eq(1L), any(MultipartFile.class))).thenReturn(savedRecord());
        when(aiClient.ocrNote(anyMap(), eq("note-9"))).thenReturn(null);

        ApiResponse<Map<String, Object>> resp = controller.ocr(file, 0);

        assertEquals("", resp.data().get("markdown"));
        assertEquals(Map.of(), resp.data().get("stats"));
        assertEquals(List.of(), resp.data().get("warnings"));
        ArgumentCaptor<Map<String, Object>> payload = ArgumentCaptor.forClass(Map.class);
        verify(aiClient).ocrNote(payload.capture(), eq("note-9"));
        assertEquals(1, payload.getValue().get("segments"));
    }

    @Test
    void saveDerivesTitleAndNoteKeyThenInserts() {
        doAnswer(inv -> {
            UserStudyNote note = inv.getArgument(0);
            note.setId(77L);
            return 1;
        }).when(noteMapper).insert(any(UserStudyNote.class));

        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("markdown", "# 我的错题笔记\n第二行");
        payload.put("fileId", 5);

        ApiResponse<Map<String, Object>> resp = controller.save(payload);

        assertEquals(77L, resp.data().get("id"));
        assertEquals("我的错题笔记", resp.data().get("title"));
        ArgumentCaptor<UserStudyNote> captor = ArgumentCaptor.forClass(UserStudyNote.class);
        verify(noteMapper).insert(captor.capture());
        UserStudyNote saved = captor.getValue();
        assertEquals(1L, saved.getUserId());
        assertEquals("note-5", saved.getNoteKey());
        assertEquals("handwritten-note", saved.getSource());
    }

    @Test
    void saveFallsBackToDefaultTitleWhenFirstLineIsEmpty() {
        doAnswer(inv -> {
            UserStudyNote note = inv.getArgument(0);
            note.setId(78L);
            return 1;
        }).when(noteMapper).insert(any(UserStudyNote.class));

        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("markdown", "#   \n正文内容");
        payload.put("title", "   ");

        ApiResponse<Map<String, Object>> resp = controller.save(payload);

        assertEquals("手写笔记", resp.data().get("title"));
    }

    @Test
    void saveRejectsBlankMarkdown() {
        BizException ex = assertThrows(BizException.class, () -> controller.save(Map.of("markdown", "   ")));
        assertTrue(ex.getMessage().contains("为空"));
    }

    @Test
    void endpointsRequireLogin() {
        UserContext.clear();
        MultipartFile file = Mockito.mock(MultipartFile.class);
        BizException ocrEx = assertThrows(BizException.class, () -> controller.ocr(file, 2));
        assertEquals(401, ocrEx.getCode());
        BizException saveEx = assertThrows(BizException.class, () -> controller.save(Map.of("markdown", "x")));
        assertEquals(401, saveEx.getCode());
    }
}
