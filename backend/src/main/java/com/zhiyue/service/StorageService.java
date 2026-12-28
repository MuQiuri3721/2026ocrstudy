package com.zhiyue.service;

import com.drew.imaging.ImageMetadataReader;
import com.drew.metadata.Metadata;
import com.drew.metadata.exif.ExifIFD0Directory;
import com.zhiyue.common.BizException;
import com.zhiyue.entity.FileRecord;
import com.zhiyue.mapper.FileRecordMapper;
import org.apache.pdfbox.Loader;
import org.apache.pdfbox.pdmodel.PDDocument;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import org.springframework.web.multipart.MultipartFile;

import javax.imageio.ImageIO;
import java.awt.geom.AffineTransform;
import java.awt.image.AffineTransformOp;
import java.awt.image.BufferedImage;
import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.security.MessageDigest;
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

        byte[] bytes;
        try {
            bytes = file.getBytes();
        } catch (IOException ex) {
            throw new BizException("文件读取失败");
        }

        String ext = detectExt(bytes);
        String mime = switch (ext) {
            case "jpg" -> "image/jpeg";
            case "png" -> "image/png";
            default -> "application/pdf";
        };

        String month = YearMonth.now().toString();
        String fileName = UUID.randomUUID().toString().replace("-", "") + "." + ext;
        Path dir = root.resolve(month);
        Path target = dir.resolve(fileName);

        try {
            Files.createDirectories(dir);
            if ("pdf".equals(ext)) {
                Files.write(target, bytes);
            } else {
                writeReEncodedImage(bytes, target, ext);
            }
        } catch (IOException ex) {
            throw new BizException("文件写入失败: " + ex.getMessage());
        }

        int pages = countPages(target, ext);
        if (pages <= 0) {
            deleteQuietly(target);
            throw new BizException(400, "文件内容为空或页数为 0");
        }
        if (pages > MAX_PAGES) {
            deleteQuietly(target);
            throw new BizException("PDF 页数超过 50 页");
        }

        FileRecord record = new FileRecord();
        record.setUserId(userId);
        record.setOriginalName(safeName(file.getOriginalFilename(), ext));
        record.setStoragePath(month + "/" + fileName);
        record.setExt(ext);
        record.setMime(mime);
        record.setSize((long) bytes.length);
        record.setPageCount(pages);
        record.setSha256(sha256Hex(bytes));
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

    /**
     * 安全解析预览图路径：只允许落在上传目录或数据目录内，拒绝路径穿越。
     */

    /** 原始文件名只用于展示：去掉路径分隔符并截断，避免超长名撞穿库列或落盘路径。 */
    static String safeName(String original, String ext) {
        String name = (original == null || original.isBlank()) ? "unnamed." + ext : original;
        name = name.replace('\\', '_').replace('/', '_').trim();
        if (name.isBlank()) {
            name = "unnamed." + ext;
        }
        if (name.length() > 120) {
            String tail = name.substring(name.length() - 20);
            name = name.substring(0, 100) + tail;
        }
        return name;
    }

    public Path resolvePreview(String relativePath) {
        if (relativePath == null || relativePath.isBlank()) {
            throw new BizException(404, "图片不存在");
        }
        String normalizedInput = relativePath.trim().replace('\\', '/');
        while (normalizedInput.startsWith("/")) {
            normalizedInput = normalizedInput.substring(1);
        }
        if (normalizedInput.isBlank()) {
            throw new BizException(404, "图片不存在");
        }

        Path dataRoot = root.getParent();
        Path processedRoot = dataRoot == null ? null : dataRoot.resolve("processed").normalize();

        // 严格按目录归属解析：uploads/ 仅对照 root，processed/ 仅对照 processedRoot，不放开 dataRoot 根目录
        record Candidate(Path base, String rel) {}
        java.util.List<Candidate> candidates = new java.util.ArrayList<>();
        if (normalizedInput.startsWith("uploads/")) {
            candidates.add(new Candidate(root, normalizedInput.substring("uploads/".length())));
        } else if (normalizedInput.startsWith("processed/") && processedRoot != null) {
            candidates.add(new Candidate(processedRoot, normalizedInput.substring("processed/".length())));
        }
        candidates.add(new Candidate(root, normalizedInput));
        if (processedRoot != null) {
            candidates.add(new Candidate(processedRoot, normalizedInput));
        }

        for (Candidate c : candidates) {
            Path resolved = c.base().resolve(c.rel()).normalize();
            if (!resolved.startsWith(c.base())) {
                throw new BizException(403, "非法文件路径");
            }
            if (Files.isRegularFile(resolved)) {
                return resolved;
            }
        }
        throw new BizException(404, "图片不存在");
    }

    /**
     * 用 ImageIO 重新编码，剥离 EXIF 等隐私元数据；同时按 EXIF Orientation 摆正方向，
     * 避免手机竖拍照片重编码后变横。
     */
    private void writeReEncodedImage(byte[] bytes, Path target, String ext) throws IOException {
        try (var iis = ImageIO.createImageInputStream(new ByteArrayInputStream(bytes))) {
            var readers = iis == null ? java.util.Collections.emptyIterator() : ImageIO.getImageReaders(iis);
            if (readers.hasNext()) {
                var reader = (javax.imageio.ImageReader) readers.next();
                try {
                    reader.setInput(iis, true, true);
                    int w = reader.getWidth(0);
                    int h = reader.getHeight(0);
                    if (w <= 0 || h <= 0 || w > 10_000 || h > 10_000 || (long) w * h > 40_000_000L) {
                        throw new BizException(400, "图片尺寸过大或无效（最大支持 10000×10000）");
                    }
                } finally {
                    reader.dispose();
                }
            }
        }
        BufferedImage image = ImageIO.read(new ByteArrayInputStream(bytes));
        if (image == null) {
            throw new BizException("图片解析失败，文件可能已损坏");
        }
        BufferedImage oriented = rotateByOrientation(image, readOrientation(bytes));
        BufferedImage output = oriented;
        String format = ext;
        if ("jpg".equals(ext) && oriented.getType() != BufferedImage.TYPE_INT_RGB) {
            output = new BufferedImage(oriented.getWidth(), oriented.getHeight(), BufferedImage.TYPE_INT_RGB);
            java.awt.Graphics g = output.getGraphics();
            try {
                g.drawImage(oriented, 0, 0, java.awt.Color.WHITE, null);
            } finally {
                g.dispose();
            }
        }
        if (!ImageIO.write(output, format, target.toFile())) {
            throw new BizException("图片编码失败");
        }
    }

    private int readOrientation(byte[] bytes) {
        try {
            Metadata metadata = ImageMetadataReader.readMetadata(new ByteArrayInputStream(bytes));
            ExifIFD0Directory directory = metadata.getFirstDirectoryOfType(ExifIFD0Directory.class);
            if (directory != null && directory.containsTag(ExifIFD0Directory.TAG_ORIENTATION)) {
                return directory.getInt(ExifIFD0Directory.TAG_ORIENTATION);
            }
        } catch (Exception ignored) {
            // PNG 或无 EXIF 的图片按默认方向处理
        }
        return 1;
    }

    private BufferedImage rotateByOrientation(BufferedImage image, int orientation) {
        int degrees = switch (orientation) {
            case 3 -> 180;
            case 6 -> 90;
            case 8 -> 270;
            default -> 0;
        };
        if (degrees == 0) {
            return image;
        }
        double radians = Math.toRadians(degrees);
        int width = image.getWidth();
        int height = image.getHeight();
        int newWidth = (degrees == 90 || degrees == 270) ? height : width;
        int newHeight = (degrees == 90 || degrees == 270) ? width : height;

        AffineTransform transform = new AffineTransform();
        transform.translate(newWidth / 2.0, newHeight / 2.0);
        transform.rotate(radians);
        transform.translate(-width / 2.0, -height / 2.0);

        int targetType = image.getColorModel().hasAlpha() ? BufferedImage.TYPE_INT_ARGB : BufferedImage.TYPE_INT_RGB;
        BufferedImage rotated = new BufferedImage(newWidth, newHeight, targetType);
        java.awt.Graphics2D g = rotated.createGraphics();
        try {
            g.setRenderingHint(java.awt.RenderingHints.KEY_INTERPOLATION,
                    java.awt.RenderingHints.VALUE_INTERPOLATION_BILINEAR);
            g.drawImage(image, transform, null);
        } finally {
            g.dispose();
        }
        return rotated;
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

    private String detectExt(byte[] head) {
        if (head.length < 4) {
            throw new BizException("无法识别的文件类型");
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

    private String sha256Hex(byte[] bytes) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            return HexFormat.of().formatHex(digest.digest(bytes));
        } catch (Exception ex) {
            throw new IllegalStateException("SHA-256 计算失败", ex);
        }
    }

    private void deleteQuietly(Path path) {
        try {
            Files.deleteIfExists(path);
        } catch (IOException ignored) {
            // 清理失败不影响主流程
        }
    }
}
