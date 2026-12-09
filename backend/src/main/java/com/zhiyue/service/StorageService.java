package com.zhiyue.service;

import com.zhiyue.common.BizException;
import com.zhiyue.entity.FileRecord;
import com.zhiyue.mapper.FileRecordMapper;
import org.apache.pdfbox.Loader;
import org.apache.pdfbox.pdmodel.PDDocument;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.security.DigestInputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.YearMonth;
import java.util.HexFormat;
import java.util.UUID;

@Service
public class StorageService {

    private static final long MAX_SIZE = 20L * 1024 * 1024;
    private static final int MAX_PAGES = 50;

    private final Path root;
    private final FileRecordMapper fileRecordMapper;

    public StorageService(@Value("${app.storage.root:./data/uploads}") String root,
                          FileRecordMapper fileRecordMapper) {
        this.root = Paths.get(root).toAbsolutePath().normalize();
        this.fileRecordMapper = fileRecordMapper;
    }

    public FileRecord save(Long userId, MultipartFile file) {
        if (file == null || file.isEmpty()) {
            throw new BizException("文件为空");
        }
        if (file.getSize() > MAX_SIZE) {
            throw new BizException("文件超过 20 MB");
        }

        String ext = detectExt(file);
        String mime = switch (ext) {
            case "jpg", "jpeg" -> "image/jpeg";
            case "png" -> "image/png";
            default -> "application/pdf";
        };
        String normalizedExt = "jpeg".equals(ext) ? "jpg" : ext;

        String month = YearMonth.now().toString();
        String fileName = UUID.randomUUID().toString().replace("-", "") + "." + normalizedExt;
        Path dir = root.resolve(month);
        Path target = dir.resolve(fileName);

        MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
            Files.createDirectories(dir);
            try (InputStream in = file.getInputStream();
                 DigestInputStream dis = new DigestInputStream(in, digest);
                 OutputStream out = Files.newOutputStream(target)) {
                dis.transferTo(out);
            }
        } catch (IOException | NoSuchAlgorithmException ex) {
            throw new BizException("文件写入失败: " + ex.getMessage());
        }

        String sha256 = HexFormat.of().formatHex(digest.digest());
        int pages = countPages(target, normalizedExt);
        if (pages > MAX_PAGES) {
            deleteQuietly(target);
            throw new BizException("PDF 页数超过 50 页");
        }

        FileRecord record = new FileRecord();
        record.setUserId(userId);
        record.setOriginalName(file.getOriginalFilename());
        record.setStoragePath(month + "/" + fileName);
        record.setExt(normalizedExt);
        record.setMime(mime);
        record.setSize(file.getSize());
        record.setPageCount(pages);
        record.setSha256(sha256);
        fileRecordMapper.insert(record);
        return record;
    }

    public FileRecord requireOwned(Long fileId) {
        FileRecord record = fileRecordMapper.selectById(fileId);
        if (record == null) {
            throw new BizException(404, "文件不存在");
        }
        return record;
    }

    private int countPages(Path file, String ext) {
        if (!"pdf".equals(ext)) {
            return 1;
        }
        try (PDDocument doc = Loader.loadPDF(file.toFile())) {
            return doc.getNumberOfPages();
        } catch (IOException ex) {
            deleteQuietly(file);
            throw new BizException("PDF 解析失败，文件可能已损坏");
        }
    }

    private String detectExt(MultipartFile file) {
        byte[] head = new byte[8];
        try (InputStream in = file.getInputStream()) {
            int read = in.read(head);
            if (read < 4) {
                throw new BizException("无法识别的文件类型");
            }
        } catch (IOException ex) {
            throw new BizException("文件读取失败");
        }
        if ((head[0] & 0xFF) == 0xFF && (head[1] & 0xFF) == 0xD8 && (head[2] & 0xFF) == 0xFF) {
            return "jpg";
        }
        if ((head[0] & 0xFF) == 0x89 && head[1] == 'P' && head[2] == 'N' && head[3] == 'G') {
            return "png";
        }
        if (head[0] == '%' && head[1] == 'P' && head[2] == 'D' && head[3] == 'F') {
            return "pdf";
        }
        throw new BizException("仅支持 JPG / PNG / PDF");
    }

    private void deleteQuietly(Path path) {
        try {
            Files.deleteIfExists(path);
        } catch (IOException ignored) {
            // 清理失败不影响主流程
        }
    }
}
