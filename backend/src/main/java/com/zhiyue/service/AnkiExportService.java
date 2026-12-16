package com.zhiyue.service;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.zhiyue.entity.KnowledgePoint;
import com.zhiyue.entity.KpChunk;
import org.springframework.stereotype.Service;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.sql.Statement;
import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

/**
 * 生成标准 Anki 2.1 .apkg：ZIP 内含真实 SQLite collection.anki2（col/notes/cards/revlog/graves）
 * 与 media 映射文件，按学科/章节分组 deck，标签规范为 zhiyue::&lt;subject&gt; 与 kp::&lt;kpCode&gt;。
 */
@Service
public class AnkiExportService {

    private static final long MODEL_ID = 1720000000001L;
    private static final String DEFAULT_DECK = "知阅启思::默认";
    private static final String[] SCHEMA = {
            "CREATE TABLE col (id integer primary key, crt integer not null, mod integer not null, "
                    + "scm integer not null, ver integer not null, dty integer not null, usn integer not null, "
                    + "ls integer not null, conf text not null, models text not null, decks text not null, "
                    + "dconf text not null, tags text not null)",
            "CREATE TABLE notes (id integer primary key, guid text not null, mid integer not null, "
                    + "mod integer not null, usn integer not null, tags text not null, flds text not null, "
                    + "sfld integer not null, csum integer not null, flags integer not null, data text not null)",
            "CREATE TABLE cards (id integer primary key, nid integer not null, did integer not null, "
                    + "ord integer not null, mod integer not null, usn integer not null, type integer not null, "
                    + "queue integer not null, due integer not null, ivl integer not null, factor integer not null, "
                    + "reps integer not null, lapses integer not null, left integer not null, odue integer not null, "
                    + "odid integer not null, flags integer not null, data text not null)",
            "CREATE TABLE revlog (id integer primary key, cid integer not null, usn integer not null, "
                    + "ease integer not null, ivl integer not null, lastIvl integer not null, "
                    + "factor integer not null, time integer not null, type integer not null)",
            "CREATE TABLE graves (usn integer not null, oid integer not null, type integer not null)"
    };

    private final StudyExportQueryService queryService;
    private final PracticeSheetService practiceSheetService;
    private final ObjectMapper objectMapper;

    public AnkiExportService(StudyExportQueryService queryService,
                             PracticeSheetService practiceSheetService,
                             ObjectMapper objectMapper) {
        this.queryService = queryService;
        this.practiceSheetService = practiceSheetService;
        this.objectMapper = objectMapper;
    }

    private record DeckNote(String deckName, String frontHtml, String frontPlain,
                            String backHtml, List<String> tags) {
    }

    public byte[] buildApkg(String subject, Long taskId) {
        StudyExportQueryService.Context context = queryService.load(subject, taskId);
        List<DeckNote> notes = new ArrayList<>();

        for (PracticeSheetService.SheetItem item : practiceSheetService.items(context)) {
            String subjectCode = item.subject() == null ? "all" : item.subject();
            String deckName = deckName(context, subjectCode, item.chapter());
            String front = "<div class=\"stem\">" + escapeHtml(item.stem()) + "</div>"
                    + "<div class=\"kp\">知识点：" + escapeHtml(item.kpName()) + "</div>";
            StringBuilder back = new StringBuilder();
            back.append("<div class=\"answer\">参考答案：").append(escapeHtml(item.referenceAnswer()))
                    .append("</div>");
            // 非错题没有错因，不输出「错因：无」这种空卡片
            if (item.errorType() != null && !item.errorType().isBlank() && !"无".equals(item.errorType())) {
                back.append("<div class=\"error\">错因：").append(escapeHtml(item.errorType())).append("</div>");
            }
            back.append("<div class=\"explain\">解析：").append(escapeHtml(item.explanation())).append("</div>");
            appendPrerequisites(back, context, item.kpCode());
            List<String> tags = new ArrayList<>();
            tags.add("zhiyue::" + subjectCode);
            tags.add("kp::" + item.kpCode());
            tags.add("variant".equals(item.itemType()) ? "type::variant" : "type::wrong");
            notes.add(new DeckNote(deckName, front, item.stem(), back.toString(), tags));
        }

        for (Map.Entry<String, List<KpChunk>> entry : context.chunksByKp().entrySet()) {
            String kpCode = entry.getKey();
            KnowledgePoint point = context.kpByCode().get(kpCode);
            String subjectCode = point == null || point.getSubject() == null
                    ? context.effectiveSubject() : point.getSubject();
            String chapter = point == null || point.getChapter() == null || point.getChapter().isBlank()
                    ? "综合专题" : point.getChapter();
            String deckName = deckName(context, subjectCode, chapter);
            String kpName = context.kpName(kpCode);

            for (KpChunk chunk : entry.getValue()) {
                String typeLabel = chunkTypeLabel(chunk.getChunkType());
                String front = "<div class=\"kp\">知识点：" + escapeHtml(kpName) + "</div>"
                        + "<div class=\"type\">" + escapeHtml(typeLabel) + "</div>";
                StringBuilder back = new StringBuilder();
                back.append("<div class=\"card\">").append(escapeHtml(chunk.getContent())).append("</div>");
                appendPrerequisites(back, context, kpCode);
                List<String> tags = new ArrayList<>();
                tags.add("zhiyue::" + subjectCode);
                tags.add("kp::" + kpCode);
                tags.add("type::card");
                notes.add(new DeckNote(deckName, front, kpName + " " + typeLabel, back.toString(), tags));
            }
        }

        return buildCollection(notes);
    }

    private void appendPrerequisites(StringBuilder back, StudyExportQueryService.Context context, String kpCode) {
        List<String> prerequisites = context.prerequisitesByKp().getOrDefault(kpCode, List.of());
        if (prerequisites.isEmpty()) {
            return;
        }
        List<String> names = prerequisites.stream().map(context::kpName).toList();
        back.append("<div class=\"prereq\">先修链：").append(escapeHtml(String.join("、", names)))
                .append("</div>");
    }

    private String deckName(StudyExportQueryService.Context context, String subjectCode, String chapter) {
        String subjectName = context.subjectName(subjectCode);
        String safeChapter = chapter == null || chapter.isBlank() ? "综合专题" : chapter;
        return "知阅启思::" + subjectName + "::" + safeChapter;
    }

    private String chunkTypeLabel(String chunkType) {
        if (chunkType == null) {
            return "知识卡";
        }
        return switch (chunkType) {
            case "definition" -> "概念定义";
            case "method" -> "方法技巧";
            case "pitfall" -> "易错提醒";
            case "example" -> "典型例题";
            default -> chunkType;
        };
    }

    private byte[] buildCollection(List<DeckNote> notes) {
        Path database = null;
        try {
            database = Files.createTempFile("zhiyue-anki-", ".anki2");
            Class.forName("org.sqlite.JDBC");
            try (Connection connection = DriverManager.getConnection(
                    "jdbc:sqlite:" + database.toAbsolutePath())) {
                createSchema(connection);
                Map<String, Long> deckIds = new LinkedHashMap<>();
                if (notes.isEmpty()) {
                    deckIds.put(DEFAULT_DECK, 1L);
                } else {
                    for (DeckNote note : notes) {
                        if (!deckIds.containsKey(note.deckName())) {
                            deckIds.put(note.deckName(), (long) deckIds.size() + 1);
                        }
                    }
                }
                long nowMillis = System.currentTimeMillis();
                long createdSeconds = Instant.now().getEpochSecond();
                insertCollection(connection, createdSeconds, nowMillis, deckIds);
                insertNotesAndCards(connection, notes, deckIds, nowMillis);
            }
            byte[] collection = Files.readAllBytes(database);
            return zip(collection);
        } catch (IOException | SQLException | ClassNotFoundException ex) {
            throw new IllegalStateException("生成 Anki .apkg 失败", ex);
        } finally {
            if (database != null) {
                try {
                    Files.deleteIfExists(database);
                } catch (IOException ignored) {
                    // 临时文件清理失败不影响导出结果
                }
            }
        }
    }

    private void createSchema(Connection connection) throws SQLException {
        try (Statement statement = connection.createStatement()) {
            for (String ddl : SCHEMA) {
                statement.execute(ddl);
            }
        }
    }

    private void insertCollection(Connection connection, long createdSeconds, long nowMillis,
                                  Map<String, Long> deckIds) throws SQLException {
        try (PreparedStatement statement = connection.prepareStatement(
                "INSERT INTO col (id,crt,mod,scm,ver,dty,usn,ls,conf,models,decks,dconf,tags) "
                        + "VALUES (1,?,?,?,11,0,0,0,?,?,?,?,?)")) {
            statement.setLong(1, createdSeconds);
            statement.setLong(2, nowMillis);
            statement.setLong(3, nowMillis);
            statement.setString(4, json(collectionConf()));
            statement.setString(5, json(models(nowMillis)));
            statement.setString(6, json(decks(createdSeconds, deckIds)));
            statement.setString(7, json(Map.of("1", deckConf())));
            statement.setString(8, "{}");
            statement.executeUpdate();
        }
    }

    private void insertNotesAndCards(Connection connection, List<DeckNote> notes,
                                     Map<String, Long> deckIds, long nowMillis) throws SQLException {
        long base = System.currentTimeMillis() * 1000L;
        try (PreparedStatement noteStatement = connection.prepareStatement(
                "INSERT INTO notes (id,guid,mid,mod,usn,tags,flds,sfld,csum,flags,data) "
                        + "VALUES (?,?,?,?,0,?,?,?,?,0,'')");
             PreparedStatement cardStatement = connection.prepareStatement(
                     "INSERT INTO cards (id,nid,did,ord,mod,usn,type,queue,due,ivl,factor,reps,lapses,"
                             + "left,odue,odid,flags,data) VALUES (?,?,?,0,?,0,0,0,?,0,0,0,0,0,0,0,0,'')")) {
            int index = 0;
            for (DeckNote note : notes) {
                long noteId = base + index;
                long cardId = base + 500_000L + index;
                String tags = " " + String.join(" ", note.tags()) + " ";
                String fields = note.frontHtml() + "\u001f" + note.backHtml();

                noteStatement.setLong(1, noteId);
                noteStatement.setString(2, sha1(note.frontPlain() + "|" + note.deckName() + "|" + index));
                noteStatement.setLong(3, MODEL_ID);
                noteStatement.setLong(4, nowMillis);
                noteStatement.setString(5, tags);
                noteStatement.setString(6, fields);
                noteStatement.setString(7, note.frontPlain());
                noteStatement.setLong(8, checksum(note.frontPlain()));
                noteStatement.executeUpdate();

                cardStatement.setLong(1, cardId);
                cardStatement.setLong(2, noteId);
                cardStatement.setLong(3, deckIds.getOrDefault(note.deckName(), 1L));
                cardStatement.setLong(4, nowMillis);
                cardStatement.setLong(5, index + 1L);
                cardStatement.executeUpdate();
                index++;
            }
        }
    }

    private Map<String, Object> collectionConf() {
        Map<String, Object> conf = new LinkedHashMap<>();
        conf.put("activeDecks", List.of(1));
        conf.put("curDeck", 1);
        conf.put("newSpread", 0);
        conf.put("collapseTime", 1200);
        conf.put("timeLim", 0);
        conf.put("estTimes", true);
        conf.put("dueCounts", true);
        conf.put("curModel", MODEL_ID);
        conf.put("nextPos", 1);
        conf.put("sortType", "noteFld");
        conf.put("sortBackwards", false);
        return conf;
    }

    private Map<String, Object> models(long nowMillis) {
        Map<String, Object> template = new LinkedHashMap<>();
        template.put("name", "回忆");
        template.put("ord", 0);
        template.put("qfmt", "{{Front}}");
        template.put("afmt", "{{FrontSide}}<hr id=answer>{{Back}}");
        template.put("bqfmt", "");
        template.put("bafmt", "");
        template.put("bfont", "");
        template.put("bsize", 0);

        Map<String, Object> model = new LinkedHashMap<>();
        model.put("id", MODEL_ID);
        model.put("name", "知阅启思错题卡");
        model.put("type", 0);
        model.put("mod", nowMillis / 1000L);
        model.put("usn", 0);
        model.put("sortf", 0);
        model.put("did", 1);
        model.put("tmpls", List.of(template));
        model.put("flds", List.of(field("Front", 0), field("Back", 1)));
        model.put("css", ".card { font-family: 'Microsoft YaHei', 'Noto Sans CJK SC', sans-serif; "
                + "font-size: 18px; text-align: left; } .kp { color: #555; font-size: 14px; margin-top: 8px; } "
                + ".answer { font-weight: bold; } .prereq { color: #444; margin-top: 8px; }");
        model.put("latexPre", "\\documentclass[12pt]{article}\\special{papersize=3in,5in}"
                + "\\usepackage[utf8]{inputenc}\\usepackage{amssymb,amsmath}\\pagestyle{empty}"
                + "\\setlength{\\parindent}{0in}\\begin{document}");
        model.put("latexPost", "\\end{document}");
        model.put("latexsvg", false);
        model.put("req", List.of(List.of(0, "all", List.of(0))));
        model.put("tags", List.of());
        model.put("vers", List.of());
        return Map.of(String.valueOf(MODEL_ID), model);
    }

    private Map<String, Object> field(String name, int order) {
        Map<String, Object> field = new LinkedHashMap<>();
        field.put("name", name);
        field.put("ord", order);
        field.put("sticky", false);
        field.put("rtl", false);
        field.put("font", "Arial");
        field.put("size", 20);
        field.put("media", List.of());
        return field;
    }

    private Map<String, Object> decks(long createdSeconds, Map<String, Long> deckIds) {
        Map<String, Object> decks = new LinkedHashMap<>();
        for (Map.Entry<String, Long> entry : deckIds.entrySet()) {
            Map<String, Object> deck = new LinkedHashMap<>();
            deck.put("id", entry.getValue());
            deck.put("name", entry.getKey());
            deck.put("mod", createdSeconds);
            deck.put("usn", 0);
            deck.put("desc", "");
            deck.put("dyn", 0);
            deck.put("collapsed", false);
            deck.put("browserCollapsed", false);
            deck.put("newToday", List.of(0, 0));
            deck.put("revToday", List.of(0, 0));
            deck.put("lrnToday", List.of(0, 0));
            deck.put("timeToday", List.of(0, 0));
            deck.put("conf", 1);
            deck.put("extendNew", 10);
            deck.put("extendRev", 50);
            decks.put(String.valueOf(entry.getValue()), deck);
        }
        return decks;
    }

    private Map<String, Object> deckConf() {
        Map<String, Object> conf = new LinkedHashMap<>();
        conf.put("id", 1);
        conf.put("name", "Default");
        conf.put("mod", 0);
        conf.put("usn", 0);
        conf.put("maxTaken", 60);
        conf.put("autoplay", true);
        conf.put("timer", 0);
        conf.put("replayq", true);
        conf.put("badge", 0);
        conf.put("new", Map.of("delays", List.of(1, 10), "ints", List.of(1, 4, 7),
                "initialFactor", 2500, "order", 1, "perDay", 20));
        conf.put("rev", Map.of("perDay", 200, "ease4", 1.3, "fuzz", 0.05,
                "minSpace", 1, "ivlFct", 1, "maxIvl", 36500, "hardFactor", 1.2));
        conf.put("lapse", Map.of("delays", List.of(10), "mult", 0, "minInt", 1,
                "leechFails", 8, "leechAction", 0));
        conf.put("dyn", false);
        return conf;
    }

    private String json(Object value) {
        try {
            return objectMapper.writeValueAsString(value);
        } catch (Exception ex) {
            throw new IllegalStateException("Anki JSON 序列化失败", ex);
        }
    }

    private byte[] zip(byte[] collection) {
        try (ByteArrayOutputStream output = new ByteArrayOutputStream();
             ZipOutputStream zip = new ZipOutputStream(output, StandardCharsets.UTF_8)) {
            zip.putNextEntry(new ZipEntry("collection.anki2"));
            zip.write(collection);
            zip.closeEntry();
            zip.putNextEntry(new ZipEntry("media"));
            zip.write("{}".getBytes(StandardCharsets.UTF_8));
            zip.closeEntry();
            zip.finish();
            return output.toByteArray();
        } catch (IOException ex) {
            throw new IllegalStateException("Anki 压缩包生成失败", ex);
        }
    }

    private static long checksum(String text) {
        byte[] hash = sha1Bytes(text);
        long value = 0;
        for (int index = 0; index < 4; index++) {
            value = (value << 8) | (hash[index] & 0xFF);
        }
        return value;
    }

    private static String sha1(String text) {
        byte[] hash = sha1Bytes(text);
        StringBuilder hex = new StringBuilder(hash.length * 2);
        for (byte item : hash) {
            hex.append(String.format("%02x", item));
        }
        return hex.toString();
    }

    private static byte[] sha1Bytes(String text) {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-1");
            return digest.digest(text.getBytes(StandardCharsets.UTF_8));
        } catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-1 不可用", ex);
        }
    }

    private static String escapeHtml(String text) {
        if (text == null) {
            return "";
        }
        return text.replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace("\"", "&quot;")
                .replace("\n", "<br>");
    }
}
