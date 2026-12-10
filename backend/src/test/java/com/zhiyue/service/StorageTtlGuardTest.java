package com.zhiyue.service;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.FileTime;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.temporal.ChronoUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class StorageTtlGuardTest {

    @TempDir
    Path tempDir;

    @Test
    void deletesOnlyExpiredFiles() throws IOException {
        Path expired = Files.writeString(tempDir.resolve("expired.png"), "old");
        Files.setLastModifiedTime(expired, FileTime.from(Instant.now().minus(40, ChronoUnit.DAYS)));
        Path fresh = Files.writeString(tempDir.resolve("fresh.png"), "new");

        StorageTtlGuard guard = new StorageTtlGuard(tempDir.toString(), 30);
        int deleted = guard.purgeBefore(LocalDateTime.now().minusDays(30));

        assertEquals(1, deleted);
        assertFalse(Files.exists(expired));
        assertTrue(Files.exists(fresh));
    }

    @Test
    void missingRootIsNoop() {
        StorageTtlGuard guard = new StorageTtlGuard(tempDir.resolve("missing").toString(), 30);
        assertEquals(0, guard.purgeBefore(LocalDateTime.now().minusDays(30)));
    }
}
