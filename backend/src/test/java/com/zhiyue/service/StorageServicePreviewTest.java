package com.zhiyue.service;

import com.zhiyue.common.BizException;
import com.zhiyue.mapper.FileRecordMapper;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.mockito.Mockito;

import java.nio.file.Files;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class StorageServicePreviewTest {

    @TempDir
    Path tempDir;

    @Test
    void resolvesUploadsPrefixedAndRelativePathsAndBlocksTraversal() throws Exception {
        Path uploadsRoot = tempDir.resolve("data").resolve("uploads");
        Path monthDir = uploadsRoot.resolve("2026-12");
        Files.createDirectories(monthDir);
        Path rawImg = monthDir.resolve("sample.png");
        Path procImg = monthDir.resolve("sample_processed.png");
        Files.writeString(rawImg, "raw");
        Files.writeString(procImg, "proc");
        Files.writeString(tempDir.resolve("data").resolve("dump.sql"), "secret");

        StorageService svc = new StorageService(uploadsRoot.toString(), Mockito.mock(FileRecordMapper.class));

        assertEquals(rawImg.normalize(), svc.resolvePreview("uploads/2026-12/sample.png"));
        assertEquals(procImg.normalize(), svc.resolvePreview("uploads/2026-12/sample_processed.png"));
        assertEquals(rawImg.normalize(), svc.resolvePreview("2026-12/sample.png"));

        BizException ex = assertThrows(BizException.class, () -> svc.resolvePreview("uploads/../dump.sql"));
        assertEquals(403, ex.getCode());
    }
}
