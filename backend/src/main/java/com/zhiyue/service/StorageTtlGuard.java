package com.zhiyue.service;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.FileTime;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.util.stream.Stream;

/**
 * 上传目录 TTL 清理：默认保留 30 天，每天凌晨清理过期原图/矫正图，避免磁盘被历史试卷占满。
 */
@Component
@ConditionalOnProperty(name = "app.storage.cleanup-enabled", havingValue = "true", matchIfMissing = true)
public class StorageTtlGuard {

    private static final Logger log = LoggerFactory.getLogger(StorageTtlGuard.class);

    private final Path root;
    private final int ttlDays;

    public StorageTtlGuard(@Value("${app.storage.root:./data/uploads}") String root,
                           @Value("${app.storage.ttl-days:30}") int ttlDays) {
        this.root = Path.of(root).toAbsolutePath().normalize();
        this.ttlDays = Math.max(1, ttlDays);
    }

    @Scheduled(cron = "${app.storage.cleanup-cron:0 30 3 * * *}")
    public void purgeExpired() {
        int deleted = purgeBefore(LocalDateTime.now().minusDays(ttlDays));
        if (deleted > 0) {
            log.info("storage ttl cleanup removed {} files older than {} days", deleted, ttlDays);
        }
    }

    int purgeBefore(LocalDateTime cutoff) {
        if (!Files.isDirectory(root)) {
            return 0;
        }
        Instant threshold = cutoff.atZone(ZoneId.systemDefault()).toInstant();
        int[] deleted = {0};
        try (Stream<Path> walk = Files.walk(root)) {
            walk.filter(Files::isRegularFile).forEach(path -> {
                try {
                    FileTime modified = Files.getLastModifiedTime(path);
                    if (modified.toInstant().isBefore(threshold)) {
                        Files.deleteIfExists(path);
                        deleted[0]++;
                    }
                } catch (IOException ex) {
                    log.warn("storage ttl cleanup failed for {}", path, ex);
                }
            });
        } catch (IOException ex) {
            log.warn("storage ttl cleanup walk failed for {}", root, ex);
        }
        return deleted[0];
    }
}
