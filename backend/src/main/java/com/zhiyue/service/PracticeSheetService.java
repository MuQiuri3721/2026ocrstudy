package com.zhiyue.service;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.google.zxing.BarcodeFormat;
import com.google.zxing.common.BitMatrix;
import com.google.zxing.qrcode.QRCodeWriter;
import com.zhiyue.common.JsonText;
import com.zhiyue.entity.KnowledgePoint;
import com.zhiyue.entity.ParseTask;
import com.zhiyue.entity.Question;
import com.zhiyue.entity.QuestionAnalysis;
import com.zhiyue.entity.QuestionKp;
import com.zhiyue.entity.VariantQuestion;
import org.apache.pdfbox.pdmodel.PDDocument;
import org.apache.pdfbox.pdmodel.PDPage;
import org.apache.pdfbox.pdmodel.PDPageContentStream;
import org.apache.pdfbox.pdmodel.common.PDRectangle;
import org.apache.pdfbox.pdmodel.font.PDFont;
import org.apache.pdfbox.pdmodel.font.PDType0Font;
import org.apache.pdfbox.pdmodel.font.PDType1Font;
import org.apache.pdfbox.pdmodel.font.Standard14Fonts;
import org.apache.pdfbox.pdmodel.graphics.image.LosslessFactory;
import org.apache.pdfbox.pdmodel.graphics.image.PDImageXObject;
import org.springframework.stereotype.Service;
import org.springframework.beans.factory.annotation.Value;

import java.awt.image.BufferedImage;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 错题纸质复习卷：结构化预览与 A4 黑白 PDF（含 ZXing 二维码回链）。
 */
@Service
public class PracticeSheetService {

    private final String frontendBaseUrl;

    private static final String[] CJK_FONT_CANDIDATES = {
            "C:/Windows/Fonts/simhei.ttf",
            "C:/Windows/Fonts/msyh.ttc",
            "C:/Windows/Fonts/simsun.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJKsc-Regular.otf",
            "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"
    };

    private final StudyExportQueryService queryService;
    private final ObjectMapper objectMapper;

    public PracticeSheetService(StudyExportQueryService queryService, ObjectMapper objectMapper,
                                @Value("${app.frontend.base-url:https://zhiyue.dreamlast.cn}") String frontendBaseUrl) {
        this.queryService = queryService;
        this.objectMapper = objectMapper;
        this.frontendBaseUrl = frontendBaseUrl.replaceAll("/+$", "");
    }

    public record SheetItem(
            Long taskId,
            Long questionId,
            Long variantId,
            String itemType,
            String markType,
            String subject,
            String kpCode,
            String kpName,
            String chapter,
            String errorType,
            BigDecimal difficulty,
            String stem,
            int answerSpaceLines,
            String referenceAnswer,
            String explanation,
            String qrUrl
    ) {
    }

    public List<SheetItem> items(StudyExportQueryService.Context context) {
        List<SheetItem> items = new ArrayList<>();
        for (Question question : context.questions()) {
            ParseTask task = context.taskById().get(question.getTaskId());
            String subject = task == null ? context.effectiveSubject() : task.getSubject();
            List<QuestionKp> mappings = context.kpByQuestion().getOrDefault(question.getId(), List.of());
            String kpCode = mappings.isEmpty() || mappings.get(0).getKpCode() == null
                    ? "GENERAL" : mappings.get(0).getKpCode();
            QuestionAnalysis analysis = context.analysisByQuestion().get(question.getId());
            // 练习卷里也会打包正确/未批改的题：它们没有错因，标「无」而不是「未归因」
            boolean isMistake = "wrong".equals(question.getMarkType()) || "half".equals(question.getMarkType());
            String errorType = !isMistake ? "无"
                    : (analysis == null || analysis.getErrorType() == null || analysis.getErrorType().isBlank()
                            ? "未归因" : analysis.getErrorType());

            items.add(new SheetItem(
                    question.getTaskId(),
                    question.getId(),
                    null,
                    "question",
                    question.getMarkType(),
                    subject,
                    kpCode,
                    context.kpName(kpCode),
                    context.kpChapter(kpCode),
                    errorType,
                    question.getDifficulty(),
                    safeStem(question.getStem()),
                    4,
                    answerOf(question),
                    explanationOf(analysis),
                    itemUrl(question.getTaskId(), "?q=" + question.getId())
            ));

            for (VariantQuestion variant : context.variantsByQuestion().getOrDefault(question.getId(), List.of())) {
                String variantKp = variant.getKpCode() == null || variant.getKpCode().isBlank()
                        ? kpCode : variant.getKpCode();
                items.add(new SheetItem(
                        variant.getTaskId(),
                        question.getId(),
                        variant.getId(),
                        "variant",
                        question.getMarkType(),
                        subject,
                        variantKp,
                        context.kpName(variantKp),
                        context.kpChapter(variantKp),
                        errorType,
                        variant.getDifficulty(),
                        safeStem(variant.getStem()),
                        3,
                        defaultIfBlank(variant.getAnswer(), "见解析"),
                        defaultIfBlank(variant.getExplanation(), "结合知识卡复盘变式题。"),
                        itemUrl(variant.getTaskId(), "?v=" + variant.getId())
                ));
            }
        }
        return items;
    }

    /** 练习卷条目标签：变式题单独标，普通题按批改结果标，避免把正确题印成「错题」。 */
    private static String itemLabel(SheetItem item) {
        if ("variant".equals(item.itemType())) {
            return "变式";
        }
        return switch (item.markType() == null ? "none" : item.markType()) {
            case "wrong" -> "错题";
            case "half" -> "半对";
            case "correct" -> "正确";
            default -> "未批改";
        };
    }

    public Map<String, Object> preview(String subject, Long taskId) {
        StudyExportQueryService.Context context = queryService.load(subject, taskId);
        return sheet(context, items(context), taskId);
    }

    public byte[] pdf(String subject, Long taskId, boolean includeAnswers) {
        StudyExportQueryService.Context context = queryService.load(subject, taskId);
        return renderPdf(context, items(context), taskId, includeAnswers);
    }

    private Map<String, Object> sheet(StudyExportQueryService.Context context,
                                      List<SheetItem> items, Long taskId) {
        String subject = context.effectiveSubject();
        Map<String, List<SheetItem>> byKp = new LinkedHashMap<>();
        for (SheetItem item : items) {
            byKp.computeIfAbsent(item.kpCode(), key -> new ArrayList<>()).add(item);
        }

        List<Map<String, Object>> sections = new ArrayList<>();
        int sectionNo = 1;
        for (Map.Entry<String, List<SheetItem>> entry : byKp.entrySet()) {
            Map<String, Object> section = new LinkedHashMap<>();
            section.put("sectionTitle", "专题 " + sectionNo + " · " + context.kpName(entry.getKey()));
            section.put("kpCode", entry.getKey());
            section.put("kpName", context.kpName(entry.getKey()));
            List<Map<String, Object>> entries = new ArrayList<>();
            int index = 1;
            for (SheetItem item : entry.getValue()) {
                Map<String, Object> view = new LinkedHashMap<>();
                view.put("index", index++);
                view.put("itemType", item.itemType());
                view.put("questionId", item.questionId());
                if (item.variantId() != null) {
                    view.put("variantId", item.variantId());
                }
                view.put("kpCode", item.kpCode());
                view.put("kpName", item.kpName());
                view.put("markType", item.markType());
                view.put("errorType", item.errorType());
                view.put("difficulty", item.difficulty());
                view.put("stem", item.stem());
                view.put("answerSpaceLines", item.answerSpaceLines());
                view.put("referenceAnswer", item.referenceAnswer());
                view.put("explanation", item.explanation());
                view.put("qrUrl", item.qrUrl());
                entries.add(view);
            }
            section.put("items", entries);
            sections.add(section);
            sectionNo++;
        }

        String subjectName = context.subjectName(subject);
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("sheetId", "SHEET-" + slug(subject) + "-"
                + (taskId == null ? LocalDate.now().toString().replace("-", "") : taskId));
        result.put("title", "知阅启思 · " + subjectName + "错题纸质复习卷");
        result.put("subject", subject);
        result.put("subjectName", subjectName);
        result.put("generatedAt", LocalDate.now().toString());
        result.put("qrTargetUrl", taskId == null
                ? frontendBaseUrl + "/review" : frontendBaseUrl + "/task/" + taskId);
        result.put("totalQuestions", items.size());
        result.put("estimatedMinutes", Math.max(10, items.size() * 4));
        result.put("sections", sections);
        return result;
    }

    private byte[] renderPdf(StudyExportQueryService.Context context,
                             List<SheetItem> items, Long taskId, boolean includeAnswers) {
        try (PDDocument document = new PDDocument();
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            FontChoice font = loadFont(document);
            PdfWriter writer = new PdfWriter(document, font);
            try {
                String subjectName = context.subjectName(context.effectiveSubject());
                String targetUrl = taskId == null
                        ? frontendBaseUrl + "/review" : frontendBaseUrl + "/task/" + taskId;

                writer.startPage();
                writer.qr(targetUrl, 84);
                writer.title("知阅启思 · " + subjectName + "错题纸质复习卷", 18f);
                writer.paragraph("学科：" + subjectName
                        + "    题量：" + items.size()
                        + "    预计耗时：" + Math.max(10, items.size() * 4) + " 分钟", 10f);
                writer.paragraph("生成时间：" + LocalDate.now() + "    "
                        + "扫码回链：进入对应任务或今日复习页", 10f);
                writer.divider();

                if (items.isEmpty()) {
                    writer.paragraph("暂无错题数据，先完成一份试卷再来生成复习卷吧。", 12f);
                } else {
                    int index = 1;
                    for (SheetItem item : items) {
                        writer.ensure(96);
                        writer.paragraph(index + ". [" + itemLabel(item) + "] " + item.stem(), 11.5f);
                        String meta = "知识点：" + item.kpName();
                        if (!"无".equals(item.errorType())) {
                            meta += "    错因：" + item.errorType();
                        }
                        writer.paragraph(meta, 9.5f);
                        for (int line = 0; line < item.answerSpaceLines(); line++) {
                            writer.answerLine();
                        }
                        writer.divider();
                        index++;
                    }
                }
                writer.closePage();

                if (includeAnswers) {
                    writer.startPage();
                    writer.title("参考答案与错因自查表", 16f);
                    writer.divider();
                    if (items.isEmpty()) {
                        writer.paragraph("本次复习卷暂无题目。", 11.5f);
                    } else {
                        int index = 1;
                        for (SheetItem item : items) {
                            writer.ensure(84);
                            writer.paragraph(index + ". 参考答案：" + item.referenceAnswer(), 10.5f);
                            writer.paragraph("解析 / 错因：" + item.explanation(), 9.5f);
                            writer.divider();
                            index++;
                        }
                    }
                    writer.closePage();
                }
            } finally {
                writer.closePage();
            }

            document.save(output);
            return output.toByteArray();
        } catch (IOException ex) {
            throw new IllegalStateException("生成错题复习卷 PDF 失败", ex);
        }
    }

    private FontChoice loadFont(PDDocument document) {
        try (InputStream input = getClass().getResourceAsStream("/fonts/ZhiYueCJK-Regular.ttf")) {
            if (input != null) {
                PDFont font = PDType0Font.load(document, input, true);
                font.getStringWidth("知阅启思");
                return new FontChoice(font, true);
            }
        } catch (IOException | IllegalArgumentException ignored) {
            // 字体包缺失或损坏时尝试实际包含中文字形的系统字体。
        }
        for (String path : CJK_FONT_CANDIDATES) {
            File file = new File(path);
            if (!file.isFile()) {
                continue;
            }
            try (InputStream input = new FileInputStream(file)) {
                PDFont font = PDType0Font.load(document, input, true);
                font.getStringWidth("知阅启思");
                return new FontChoice(font, true);
            } catch (Exception ignored) {
                // 尝试下一个候选字体
            }
        }
        throw new IllegalStateException("缺少可用中文字体，无法生成中文复习卷；请检查内置 fonts 资源");
    }

    private String explanationOf(QuestionAnalysis analysis) {
        if (analysis == null) {
            return "结合知识卡与课堂笔记复盘本题。";
        }
        StringBuilder text = new StringBuilder();
        String claim = firstClaimText(analysis.getClaimsJson());
        if (!claim.isBlank()) {
            text.append(claim);
        }
        if (analysis.getErrorType() != null && !analysis.getErrorType().isBlank()) {
            if (!text.isEmpty()) {
                text.append("  ");
            }
            text.append("错因：").append(analysis.getErrorType());
        }
        if (analysis.getRootCauseChain() != null && !analysis.getRootCauseChain().isBlank()) {
            String formattedChain = JsonText.rootCause(analysis.getRootCauseChain());
            if (!formattedChain.isBlank()) {
                if (!text.isEmpty()) {
                    text.append("  ");
                }
                text.append("先修链：").append(formattedChain);
            }
        }
        return text.isEmpty() ? "结合知识卡与课堂笔记复盘本题。" : text.toString();
    }

    private String firstClaimText(String claimsJson) {
        if (claimsJson == null || claimsJson.isBlank()) {
            return "";
        }
        try {
            JsonNode root = objectMapper.readTree(claimsJson);
            if (root.isArray() && !root.isEmpty()) {
                return root.get(0).path("text").asText("");
            }
        } catch (Exception ignored) {
            // 非法 JSON 不影响导出
        }
        return "";
    }

    private static String answerOf(Question question) {
        String raw = defaultIfBlank(question.getAnswerText(), question.getOriginalAnswer());
        if ("correct".equals(question.getMarkType()) && raw != null && !raw.isBlank()) {
            return raw;
        }
        if (raw != null && !raw.isBlank()) {
            return "原卷作答：" + raw + "（请对照下方归因要点订正）";
        }
        return "请结合下方双校验归因与知识卡片完成订正";
    }

    private static String safeStem(String stem) {
        return stem == null || stem.isBlank() ? "（题干缺失）" : stem;
    }

    private static String defaultIfBlank(String value, String fallback) {
        return value == null || value.isBlank() ? fallback : value;
    }

    private String itemUrl(Long taskId, String suffix) {
        return taskId == null ? frontendBaseUrl + "/review"
                : frontendBaseUrl + "/task/" + taskId + suffix;
    }

    private static String slug(String subject) {
        if (subject == null || subject.isBlank() || "all".equalsIgnoreCase(subject)) {
            return "ALL";
        }
        return subject.toUpperCase().replaceAll("[^A-Z0-9]+", "-");
    }

    private record FontChoice(PDFont font, boolean unicodeSupported) {
    }

    private static final class PdfWriter {

        private static final float MARGIN = 48f;
        private static final float PAGE_WIDTH = PDRectangle.A4.getWidth();
        private static final float PAGE_HEIGHT = PDRectangle.A4.getHeight();

        private final PDDocument document;
        private final FontChoice fontChoice;
        private PDPageContentStream stream;
        private float y;

        private PdfWriter(PDDocument document, FontChoice fontChoice) {
            this.document = document;
            this.fontChoice = fontChoice;
        }

        private void startPage() throws IOException {
            PDPage page = new PDPage(PDRectangle.A4);
            document.addPage(page);
            stream = new PDPageContentStream(document, page);
            y = PAGE_HEIGHT - MARGIN;
        }

        private void closePage() throws IOException {
            if (stream != null) {
                stream.close();
                stream = null;
            }
        }

        private void ensure(float needed) throws IOException {
            if (y < MARGIN + needed) {
                closePage();
                startPage();
            }
        }

        private void title(String text, float size) throws IOException {
            ensure(size + 10);
            writeWrapped(text, size, size * 1.35f);
            y -= 4;
        }

        private void paragraph(String text, float size) throws IOException {
            ensure(size + 8);
            writeWrapped(text, size, size * 1.55f);
        }

        private void answerLine() throws IOException {
            ensure(24);
            stream.setLineWidth(0.5f);
            stream.moveTo(MARGIN, y);
            stream.lineTo(PAGE_WIDTH - MARGIN, y);
            stream.stroke();
            y -= 24;
        }

        private void divider() throws IOException {
            ensure(14);
            stream.setLineWidth(0.4f);
            stream.moveTo(MARGIN, y);
            stream.lineTo(PAGE_WIDTH - MARGIN, y);
            stream.stroke();
            y -= 10;
        }

        private void qr(String url, float size) throws IOException {
            QRCodeWriter writer = new QRCodeWriter();
            BitMatrix matrix;
            try {
                matrix = writer.encode(url, BarcodeFormat.QR_CODE, 160, 160);
            } catch (Exception ex) {
                return;
            }
            BufferedImage image = new BufferedImage(
                    matrix.getWidth(), matrix.getHeight(), BufferedImage.TYPE_INT_RGB);
            for (int x = 0; x < matrix.getWidth(); x++) {
                for (int yy = 0; yy < matrix.getHeight(); yy++) {
                    image.setRGB(x, yy, matrix.get(x, yy) ? 0x000000 : 0xFFFFFF);
                }
            }
            PDImageXObject qrImage = LosslessFactory.createFromImage(document, image);
            float x = PAGE_WIDTH - MARGIN - size;
            float top = PAGE_HEIGHT - MARGIN - size;
            stream.drawImage(qrImage, x, top, size, size);
            y = Math.min(y, top - 8);
        }

        private void writeWrapped(String text, float size, float leading) throws IOException {
            for (String line : wrap(text, size, PAGE_WIDTH - 2 * MARGIN)) {
                ensure(leading);
                stream.beginText();
                stream.setFont(fontChoice.font(), size);
                stream.newLineAtOffset(MARGIN, y);
                stream.showText(line);
                stream.endText();
                y -= leading;
            }
        }

        private List<String> wrap(String text, float size, float maxWidth) {
            String safe = sanitizeForFont(sanitize(text));
            List<String> lines = new ArrayList<>();
            for (String paragraph : safe.split("\n", -1)) {
                StringBuilder line = new StringBuilder();
                for (int index = 0; index < paragraph.length(); index++) {
                    char ch = paragraph.charAt(index);
                    String candidate = line.toString() + ch;
                    if (!line.isEmpty() && width(candidate, size) > maxWidth) {
                        lines.add(line.toString());
                        line.setLength(0);
                    }
                    line.append(ch);
                }
                lines.add(line.toString());
            }
            return lines;
        }

        private float width(String text, float size) {
            try {
                return fontChoice.font().getStringWidth(text) / 1000f * size;
            } catch (IOException | IllegalArgumentException ex) {
                return text.length() * size * 0.6f;
            }
        }

        private String sanitize(String text) {
            String value = text == null ? "" : text;
            if (fontChoice.unicodeSupported()) {
                return value;
            }
            StringBuilder safe = new StringBuilder(value.length());
            for (int index = 0; index < value.length(); index++) {
                char ch = value.charAt(index);
                safe.append(ch == '\n' || ch <= 0xFF ? ch : '?');
            }
            return safe.toString();
        }

        /** 中文字体未必覆盖 ²/³/≤ 等数学符号，逐字探测并降级为 ASCII 等价写法。 */
        private String sanitizeForFont(String text) {
            String value = text == null ? "" : text.replace("\r", "").replace("\t", "  ");
            StringBuilder safe = new StringBuilder(value.length());
            for (int index = 0; index < value.length(); index++) {
                char ch = value.charAt(index);
                if (ch == '\n') {
                    safe.append(ch);
                    continue;
                }
                try {
                    fontChoice.font().getStringWidth(String.valueOf(ch));
                    safe.append(ch);
                } catch (IOException | IllegalArgumentException ex) {
                    safe.append(fallbackGlyph(ch));
                }
            }
            return safe.toString();
        }

        private String fallbackGlyph(char ch) {
            return switch (ch) {
                case '¹' -> "^1";
                case '²' -> "^2";
                case '³' -> "^3";
                case '⁰' -> "^0";
                case '⁴' -> "^4";
                case '⁻' -> "^-";
                case '₀' -> "_0";
                case '₁' -> "_1";
                case '₂' -> "_2";
                case '₃' -> "_3";
                case '≤' -> "<=";
                case '≥' -> ">=";
                case '≠' -> "!=";
                case '−' -> "-";
                case '×' -> "x";
                case '÷' -> "/";
                case '∞' -> "inf";
                case 'π' -> "pi";
                default -> "?";
            };
        }
    }
}
