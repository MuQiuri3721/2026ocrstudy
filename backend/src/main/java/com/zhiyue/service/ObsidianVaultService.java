package com.zhiyue.service;

import com.zhiyue.common.JsonText;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.zhiyue.common.BizException;
import com.zhiyue.common.UserContext;
import com.zhiyue.entity.KnowledgePoint;
import com.zhiyue.entity.KpChunk;
import com.zhiyue.entity.KpDependency;
import com.zhiyue.entity.Mastery;
import com.zhiyue.entity.ParseTask;
import com.zhiyue.entity.Question;
import com.zhiyue.entity.QuestionAnalysis;
import com.zhiyue.entity.QuestionKp;
import com.zhiyue.entity.UserStudyNote;
import com.zhiyue.entity.VariantQuestion;
import com.zhiyue.mapper.KnowledgePointMapper;
import com.zhiyue.mapper.KpChunkMapper;
import com.zhiyue.mapper.KpDependencyMapper;
import com.zhiyue.mapper.MasteryMapper;
import com.zhiyue.mapper.ParseTaskMapper;
import com.zhiyue.mapper.QuestionAnalysisMapper;
import com.zhiyue.mapper.QuestionKpMapper;
import com.zhiyue.mapper.QuestionMapper;
import com.zhiyue.mapper.UserStudyNoteMapper;
import com.zhiyue.mapper.VariantQuestionMapper;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

/**
 * Obsidian 双链知识库 Vault 生成引擎：
 * 自动组装 00-MOC（含 Dataview 查询）/ 01-试卷归档 / 02-错题原子卡（含 #flashcard 与用户笔记保留区）/
 * 03-知识点星图（含先修双向 [[Wikilink]]）/ 04-个人画像。
 */
@Service
public class ObsidianVaultService {

    public static final String USER_NOTES_START = "<!-- zhiyue:user-notes-start -->";
    public static final String USER_NOTES_END = "<!-- zhiyue:user-notes-end -->";

    private static final Pattern WIKILINK_RE = Pattern.compile("\\[\\[([^\\]]+)]]");

    private final ParseTaskMapper taskMapper;
    private final QuestionMapper questionMapper;
    private final QuestionKpMapper questionKpMapper;
    private final QuestionAnalysisMapper analysisMapper;
    private final VariantQuestionMapper variantMapper;
    private final KnowledgePointMapper kpMapper;
    private final KpDependencyMapper depMapper;
    private final KpChunkMapper chunkMapper;
    private final MasteryMapper masteryMapper;
    private final LearnerProfileService profileService;
    private final UserStudyNoteMapper noteMapper;
    private final String storageRoot;

    public ObsidianVaultService(ParseTaskMapper taskMapper,
                                QuestionMapper questionMapper,
                                QuestionKpMapper questionKpMapper,
                                QuestionAnalysisMapper analysisMapper,
                                VariantQuestionMapper variantMapper,
                                KnowledgePointMapper kpMapper,
                                KpDependencyMapper depMapper,
                                KpChunkMapper chunkMapper,
                                MasteryMapper masteryMapper,
                                LearnerProfileService profileService,
                                UserStudyNoteMapper noteMapper,
                                @Value("${app.storage.root:./data/uploads}") String storageRoot) {
        this.taskMapper = taskMapper;
        this.questionMapper = questionMapper;
        this.questionKpMapper = questionKpMapper;
        this.analysisMapper = analysisMapper;
        this.variantMapper = variantMapper;
        this.kpMapper = kpMapper;
        this.depMapper = depMapper;
        this.chunkMapper = chunkMapper;
        this.masteryMapper = masteryMapper;
        this.profileService = profileService;
        this.noteMapper = noteMapper;
        this.storageRoot = storageRoot;
    }

    public Map<String, Object> buildPreview(String subject, Long taskId) {
        String sub = (subject == null || subject.isBlank() || "all".equalsIgnoreCase(subject)) ? null : subject.trim();
        List<VaultFile> files = assembleFiles(sub, taskId);
        int totalLinks = files.stream().mapToInt(f -> f.wikilinks().size()).sum();

        List<Map<String, Object>> serialized = files.stream().map(f -> {
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("path", f.path());
            m.put("folder", f.folder());
            m.put("title", f.title());
            m.put("tags", f.tags());
            m.put("wikilinks", f.wikilinks());
            m.put("content", f.content());
            return m;
        }).toList();

        Map<String, Object> resp = new LinkedHashMap<>();
        resp.put("vaultName", "ZhiYue-Study-Vault" + (sub != null ? "-" + sub : ""));
        resp.put("generatedAt", LocalDate.now().toString());
        resp.put("totalFiles", files.size());
        resp.put("totalWikilinks", totalLinks);
        resp.put("files", serialized);
        return resp;
    }

    public byte[] buildZip(String subject, Long taskId) {
        String sub = (subject == null || subject.isBlank() || "all".equalsIgnoreCase(subject)) ? null : subject.trim();
        List<VaultFile> files = assembleFiles(sub, taskId);
        ByteArrayOutputStream baos = new ByteArrayOutputStream();
        try (ZipOutputStream zos = new ZipOutputStream(baos, StandardCharsets.UTF_8)) {
            for (VaultFile file : files) {
                ZipEntry entry = new ZipEntry(file.path());
                zos.putNextEntry(entry);
                zos.write(file.content().getBytes(StandardCharsets.UTF_8));
                zos.closeEntry();
            }
        } catch (IOException ex) {
            throw new IllegalStateException("Obsidian Vault ZIP 打包失败", ex);
        }
        return baos.toByteArray();
    }

    /**
     * 增量同步：把旧笔记中用户手写批注原样迁移到新生成内容，重复合并不丢失、不覆盖。
     */
    public static String mergePreservingUserNotes(String existingContent, String freshContent) {
        String fresh = freshContent == null ? "" : freshContent;
        String userNotes = extractUserNotes(existingContent);
        if (userNotes == null || userNotes.isBlank()) {
            return fresh;
        }
        int freshStart = fresh.indexOf(USER_NOTES_START);
        int freshEnd = freshStart < 0 ? -1
                : fresh.indexOf(USER_NOTES_END, freshStart + USER_NOTES_START.length());
        if (freshStart >= 0 && freshEnd >= 0) {
            return fresh.substring(0, freshStart + USER_NOTES_START.length())
                    + userNotes
                    + fresh.substring(freshEnd);
        }
        String base = fresh.endsWith("\n") ? fresh : fresh + "\n";
        return base + "\n" + USER_NOTES_START + userNotes + USER_NOTES_END + "\n";
    }

    public static boolean hasUserNotes(String content) {
        String notes = extractUserNotes(content);
        return notes != null && !notes.isBlank();
    }

    private static String extractUserNotes(String content) {
        if (content == null) {
            return null;
        }
        int start = content.indexOf(USER_NOTES_START);
        if (start < 0) {
            return null;
        }
        int bodyStart = start + USER_NOTES_START.length();
        int end = content.indexOf(USER_NOTES_END, bodyStart);
        if (end < 0) {
            return null;
        }
        return content.substring(bodyStart, end);
    }

    /** Obsidian Graph View 双链星图：文件节点 + Wikilink 引用边 + 先修依赖边。 */
    public Map<String, Object> buildGraph(String subject) {
        List<VaultFile> files = assembleFiles(normalizeSubject(subject), null);
        Map<String, Mastery> masteryByKp = new HashMap<>();
        for (Mastery mastery : masteryMapper.selectList(null)) {
            masteryByKp.put(mastery.getKpCode(), mastery);
        }

        List<Map<String, Object>> nodes = new ArrayList<>();
        Map<String, String> titleToId = new HashMap<>();
        Map<String, String> kpCodeToId = new HashMap<>();
        for (VaultFile file : files) {
            String type = nodeType(file.folder());
            Double masteryScore = null;
            if ("knowledge".equals(type)) {
                String code = readKpCode(file.content());
                if (code != null) {
                    kpCodeToId.put(code, file.path());
                    Mastery mastery = masteryByKp.get(code);
                    masteryScore = mastery == null || mastery.getScore() == null
                            ? 0.5 : mastery.getScore().doubleValue();
                }
            }
            Map<String, Object> node = new LinkedHashMap<>();
            node.put("id", file.path());
            node.put("label", file.title());
            node.put("type", type);
            node.put("folder", file.folder());
            node.put("path", file.path());
            node.put("mastery", masteryScore);
            nodes.add(node);
            titleToId.putIfAbsent(file.title(), file.path());
        }

        List<Map<String, Object>> edges = new ArrayList<>();
        Set<String> edgeKeys = new HashSet<>();
        for (VaultFile file : files) {
            for (String link : file.wikilinks()) {
                String target = titleToId.get(link);
                if (target != null && !target.equals(file.path())) {
                    addEdge(edges, edgeKeys, file.path(), target, "wikilink");
                }
            }
        }
        for (KpDependency dependency : depMapper.selectList(null)) {
            String source = kpCodeToId.get(dependency.getPrerequisiteId());
            String target = kpCodeToId.get(dependency.getTopicId());
            if (source != null && target != null && !source.equals(target)) {
                addEdge(edges, edgeKeys, source, target, "prerequisite");
            }
        }

        Map<String, Object> stats = new LinkedHashMap<>();
        stats.put("nodeCount", nodes.size());
        stats.put("edgeCount", edges.size());
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("nodes", nodes);
        result.put("edges", edges);
        result.put("stats", stats);
        return result;
    }

    /** 受控本地增量同步：写入 obsidian-vaults/user-{userId}/{vaultDirName}，已有文件无损保留用户批注。 */
    public Map<String, Object> syncLocal(String vaultDirName, String subject, Long taskId) {
        String dir = safeVaultDir(vaultDirName);
        Long userId = UserContext.getUserId();
        if (userId == null) {
            throw new BizException(401, "未登录");
        }
        Path base = Paths.get(storageRoot).toAbsolutePath().normalize().getParent();
        Path userRoot = base.resolve("obsidian-vaults").resolve("user-" + userId).normalize();
        Path vaultRoot = userRoot.resolve(dir).normalize();
        if (!vaultRoot.startsWith(userRoot) || !vaultRoot.getFileName().toString().equals(dir)) {
            throw new BizException(400, "非法 vaultDirName");
        }

        List<VaultFile> files = assembleFiles(normalizeSubject(subject), taskId);
        int created = 0;
        int updated = 0;
        int preserved = 0;
        int unchanged = 0;
        try {
            for (VaultFile file : files) {
                Path target = vaultRoot.resolve(file.path()).normalize();
                if (!target.startsWith(vaultRoot)) {
                    throw new BizException(400, "非法 Vault 文件路径");
                }
                Files.createDirectories(target.getParent());
                if (!Files.exists(target)) {
                    Files.writeString(target, file.content(), StandardCharsets.UTF_8);
                    created++;
                    continue;
                }
                String existing = Files.readString(target, StandardCharsets.UTF_8);
                boolean hasNotes = hasUserNotes(existing);
                String merged = mergePreservingUserNotes(existing, file.content());
                if (hasNotes) {
                    preserved++;
                }
                if (merged.equals(existing)) {
                    unchanged++;
                } else {
                    Files.writeString(target, merged, StandardCharsets.UTF_8);
                    updated++;
                }
            }
        } catch (IOException ex) {
            throw new BizException(500, "Vault 落盘失败: " + ex.getMessage());
        }

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("vaultPath", vaultRoot.toString());
        result.put("vaultDir", vaultRoot.getFileName().toString());
        result.put("created", created);
        result.put("updated", updated);
        result.put("preservedUserNotes", preserved);
        result.put("unchanged", unchanged);
        result.put("totalFiles", files.size());
        return result;
    }

    /** 从 Obsidian Markdown 反向导入用户批注并 upsert 到 user_study_note。 */
    @SuppressWarnings("unchecked")
    public Map<String, Object> importNotes(Map<String, Object> body) {
        List<Map<String, Object>> entries = new ArrayList<>();
        boolean fromFiles = false;
        Object rawFiles = body == null ? null : body.get("files");
        if (rawFiles instanceof List<?> list) {
            fromFiles = true;
            for (Object item : list) {
                if (item instanceof Map<?, ?> map) {
                    entries.add((Map<String, Object>) map);
                }
            }
        } else if (body != null && body.get("noteKey") != null) {
            entries.add(body);
        }

        int imported = 0;
        int skipped = 0;
        List<String> noteKeys = new ArrayList<>();
        for (Map<String, Object> entry : entries) {
            String noteKey = stringValue(entry.get(fromFiles ? "path" : "noteKey"));
            if (noteKey.isBlank()) {
                skipped++;
                continue;
            }
            String raw = stringValue(entry.get("content"));
            String notes = extractUserNotes(raw);
            if (notes == null && !fromFiles) {
                notes = raw;
            }
            if (notes == null || notes.isBlank()) {
                skipped++;
                continue;
            }
            upsertNote(noteKey, notes,
                    stringValue(entry.get("kpCode")),
                    longValue(entry.get("questionId")),
                    stringValue(entry.get("title")));
            imported++;
            noteKeys.add(noteKey);
        }

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("imported", imported);
        result.put("skipped", skipped);
        result.put("noteKeys", noteKeys);
        return result;
    }

    public List<Map<String, Object>> listNotes(String kpCode, Long questionId) {
        LambdaQueryWrapper<UserStudyNote> wrapper = new LambdaQueryWrapper<>();
        if (kpCode != null && !kpCode.isBlank()) {
            wrapper.eq(UserStudyNote::getKpCode, kpCode.trim());
        }
        if (questionId != null) {
            wrapper.eq(UserStudyNote::getQuestionId, questionId);
        }
        wrapper.orderByDesc(UserStudyNote::getUpdatedAt);
        return noteMapper.selectList(wrapper).stream().map(this::noteView).toList();
    }

    private void upsertNote(String noteKey, String content, String kpCode, Long questionId, String title) {
        String safeKey = noteKey.length() > 255 ? noteKey.substring(0, 255) : noteKey;
        String safeKp = kpCode != null && kpCode.length() > 32 ? kpCode.substring(0, 32) : kpCode;
        String rawTitle = title == null || title.isBlank() ? safeKey : title;
        String safeTitle = rawTitle.length() > 255 ? rawTitle.substring(0, 255) : rawTitle;
        UserStudyNote existing = noteMapper.selectOne(new LambdaQueryWrapper<UserStudyNote>()
                .eq(UserStudyNote::getNoteKey, safeKey));
        LocalDateTime now = LocalDateTime.now();
        if (existing == null) {
            UserStudyNote note = new UserStudyNote();
            note.setUserId(UserContext.getUserId());
            note.setNoteKey(safeKey);
            note.setKpCode(safeKp == null || safeKp.isBlank() ? null : safeKp);
            note.setQuestionId(questionId);
            note.setTitle(safeTitle);
            note.setContent(content);
            note.setSource("obsidian");
            note.setCreatedAt(now);
            note.setUpdatedAt(now);
            try {
                noteMapper.insert(note);
                return;
            } catch (org.springframework.dao.DuplicateKeyException ex) {
                existing = noteMapper.selectOne(new LambdaQueryWrapper<UserStudyNote>()
                        .eq(UserStudyNote::getNoteKey, safeKey));
                if (existing == null) {
                    throw ex;
                }
            }
        }
        existing.setContent(content);
        if (safeKp != null && !safeKp.isBlank()) {
            existing.setKpCode(safeKp);
        }
        if (questionId != null) {
            existing.setQuestionId(questionId);
        }
        if (!safeTitle.isBlank()) {
            existing.setTitle(safeTitle);
        }
        existing.setSource("obsidian");
        existing.setUpdatedAt(now);
        noteMapper.updateById(existing);
    }

    private Map<String, Object> noteView(UserStudyNote note) {
        Map<String, Object> view = new LinkedHashMap<>();
        view.put("id", note.getId());
        view.put("noteKey", note.getNoteKey());
        view.put("kpCode", note.getKpCode());
        view.put("questionId", note.getQuestionId());
        view.put("title", note.getTitle());
        view.put("content", note.getContent());
        view.put("source", note.getSource());
        view.put("updatedAt", note.getUpdatedAt());
        return view;
    }

    private List<VaultFile> applyStoredNotes(List<VaultFile> files) {
        List<UserStudyNote> notes = noteMapper.selectList(new LambdaQueryWrapper<UserStudyNote>()
                .orderByDesc(UserStudyNote::getUpdatedAt));
        if (notes.isEmpty()) {
            return files;
        }
        Map<String, UserStudyNote> byKey = new HashMap<>();
        for (UserStudyNote note : notes) {
            byKey.putIfAbsent(note.getNoteKey(), note);
        }
        List<VaultFile> out = new ArrayList<>();
        for (VaultFile file : files) {
            UserStudyNote note = byKey.get(file.path());
            if (note == null || note.getContent() == null || note.getContent().isBlank()) {
                out.add(file);
                continue;
            }
            out.add(toVaultFile(file.path(), file.folder(), file.title(), file.tags(),
                    replaceUserNotes(file.content(), note.getContent())));
        }
        return out;
    }

    private String replaceUserNotes(String content, String userNotes) {
        String block = userNotes.startsWith("\n") ? userNotes : "\n" + userNotes;
        if (!block.endsWith("\n")) {
            block = block + "\n";
        }
        int start = content.indexOf(USER_NOTES_START);
        int end = start < 0 ? -1 : content.indexOf(USER_NOTES_END, start + USER_NOTES_START.length());
        if (start >= 0 && end >= 0) {
            return content.substring(0, start + USER_NOTES_START.length()) + block + content.substring(end);
        }
        String base = content.endsWith("\n") ? content : content + "\n";
        return base + "\n" + USER_NOTES_START + block + USER_NOTES_END + "\n";
    }

    private void addEdge(List<Map<String, Object>> edges, Set<String> keys,
                         String source, String target, String relation) {
        String key = source + "|" + target + "|" + relation;
        if (!keys.add(key)) {
            return;
        }
        Map<String, Object> edge = new LinkedHashMap<>();
        edge.put("source", source);
        edge.put("target", target);
        edge.put("relation", relation);
        edges.add(edge);
    }

    private String nodeType(String folder) {
        if (folder == null) {
            return "file";
        }
        return switch (folder) {
            case "00-MOC" -> "moc";
            case "01-试卷归档" -> "exam";
            case "02-错题原子卡" -> "mistake";
            case "03-知识点星图" -> "knowledge";
            case "04-个人画像" -> "profile";
            case "05-手写笔记" -> "note";
            default -> "file";
        };
    }

    private String readKpCode(String content) {
        Matcher matcher = Pattern.compile("(?m)^kp_code:\\s*(\\S+)\\s*$").matcher(content == null ? "" : content);
        return matcher.find() ? matcher.group(1) : null;
    }

    private String safeVaultDir(String vaultDirName) {
        if (vaultDirName == null || vaultDirName.isBlank()) {
            throw new BizException(400, "vaultDirName 不能为空");
        }
        String dir = vaultDirName.trim();
        if (!dir.matches("[A-Za-z0-9_\\-\\u4e00-\\u9fa5]{1,64}")) {
            throw new BizException(400, "vaultDirName 仅允许字母、数字、下划线、中划线或中文");
        }
        return dir;
    }

    private String normalizeSubject(String subject) {
        return (subject == null || subject.isBlank() || "all".equalsIgnoreCase(subject)) ? null : subject.trim();
    }

    private String stringValue(Object value) {
        return value == null ? "" : String.valueOf(value).trim();
    }

    private Long longValue(Object value) {
        if (value instanceof Number number) {
            return number.longValue();
        }
        if (value == null || String.valueOf(value).isBlank()) {
            return null;
        }
        try {
            return Long.parseLong(String.valueOf(value).trim());
        } catch (NumberFormatException ex) {
            return null;
        }
    }

    private List<VaultFile> assembleFiles(String sub, Long taskId) {
        List<ParseTask> tasks;
        if (taskId != null) {
            ParseTask one = taskMapper.selectById(taskId);
            tasks = one == null ? List.of() : List.of(one);
        } else {
            tasks = taskMapper.selectList(new LambdaQueryWrapper<ParseTask>()
                    .eq(sub != null, ParseTask::getSubject, sub)
                    .orderByDesc(ParseTask::getCreatedAt));
        }

        Map<String, KnowledgePoint> kpByCode = new HashMap<>();
        for (KnowledgePoint kp : kpMapper.selectList(null)) {
            kpByCode.put(kp.getCode(), kp);
        }
        Map<String, Mastery> masteryByKp = new HashMap<>();
        for (Mastery m : masteryMapper.selectList(null)) {
            masteryByKp.put(m.getKpCode(), m);
        }

        Map<String, List<String>> prereqsByKp = new HashMap<>();
        Map<String, List<String>> unlocksByKp = new HashMap<>();
        for (KpDependency d : depMapper.selectList(null)) {
            if (d.getTopicId() != null && d.getPrerequisiteId() != null) {
                prereqsByKp.computeIfAbsent(d.getTopicId(), k -> new ArrayList<>()).add(d.getPrerequisiteId());
                unlocksByKp.computeIfAbsent(d.getPrerequisiteId(), k -> new ArrayList<>()).add(d.getTopicId());
            }
        }

        List<VaultFile> out = new ArrayList<>();
        Set<String> referencedKps = new LinkedHashSet<>();
        List<String> taskLinks = new ArrayList<>();
        List<String> mistakeLinks = new ArrayList<>();

        for (ParseTask task : tasks) {
            String taskSlug = sanitize(task.getTaskNo() != null ? task.getTaskNo() : "TASK-" + task.getId());
            String taskNoteName = taskSlug + "-试卷归档";
            taskLinks.add(taskNoteName);

            List<Question> qs = questionMapper.selectList(new LambdaQueryWrapper<Question>()
                    .eq(Question::getTaskId, task.getId())
                    .orderByAsc(Question::getId));
            Map<Long, QuestionAnalysis> qaByQ = new HashMap<>();
            for (QuestionAnalysis qa : analysisMapper.selectList(new LambdaQueryWrapper<QuestionAnalysis>()
                    .eq(QuestionAnalysis::getTaskId, task.getId()))) {
                qaByQ.put(qa.getQuestionId(), qa);
            }
            Map<Long, List<VariantQuestion>> varByQ = new HashMap<>();
            for (VariantQuestion v : variantMapper.selectList(new LambdaQueryWrapper<VariantQuestion>()
                    .eq(VariantQuestion::getTaskId, task.getId()))) {
                varByQ.computeIfAbsent(v.getQuestionId(), k -> new ArrayList<>()).add(v);
            }

            StringBuilder taskMd = new StringBuilder();
            taskMd.append("---\n")
                    .append("type: exam-archive\n")
                    .append("task_no: ").append(taskSlug).append("\n")
                    .append("subject: ").append(task.getSubject()).append("\n")
                    .append("status: ").append(task.getStatus()).append("\n")
                    .append("tags: [zhiyue/exam, zhiyue/").append(task.getSubject()).append("]\n")
                    .append("created: ").append(LocalDate.now()).append("\n")
                    .append("---\n\n")
                    .append("# 试卷归档：").append(taskSlug).append("\n\n")
                    .append("> 导航：[[知阅学习地图]] ｜ [[认知画像与7日攻坚处方]]\n\n")
                    .append("## 题目索引\n\n");

            int idx = 0;
            for (Question q : qs) {
                idx++;
                List<String> kpCodes = questionKpMapper.selectList(new LambdaQueryWrapper<QuestionKp>()
                                .eq(QuestionKp::getQuestionId, q.getId()))
                        .stream().map(QuestionKp::getKpCode).distinct().toList();
                referencedKps.addAll(kpCodes);
                for (String code : kpCodes) {
                    referencedKps.addAll(prereqsByKp.getOrDefault(code, List.of()));
                }

                String primaryKpCode = kpCodes.isEmpty() ? "GENERAL" : kpCodes.get(0);
                String primaryKpName = kpByCode.containsKey(primaryKpCode)
                        ? kpByCode.get(primaryKpCode).getName() : primaryKpCode;
                String qNoteTitle = sanitize(taskSlug + "-Q" + idx + "-" + primaryKpName);
                String mark = q.getMarkType() == null ? "none" : q.getMarkType();

                taskMd.append("- Q").append(idx).append("（").append(mark).append("）：[[")
                        .append(qNoteTitle).append("]] — 考点：[[")
                        .append(kpNoteName(primaryKpCode, kpByCode)).append("]]\n");

                if ("wrong".equals(mark) || "half".equals(mark) || qs.size() <= 4) {
                    mistakeLinks.add(qNoteTitle);
                    QuestionAnalysis qa = qaByQ.get(q.getId());
                    List<VariantQuestion> variants = varByQ.getOrDefault(q.getId(), List.of());
                    out.add(buildQuestionCard(task, q, idx, qNoteTitle, kpCodes, kpByCode, qa, variants, prereqsByKp));
                }
            }

            out.add(toVaultFile("01-试卷归档/" + taskNoteName + ".md", "01-试卷归档", taskNoteName,
                    List.of("zhiyue/exam", "zhiyue/" + task.getSubject()), taskMd.toString()));
        }

        // 05-手写笔记：独立拍图识别/保存的笔记自动进入双链知识库与 3D 星图，并按标题与正文匹配关联知识点
        List<String> noteLinks = new ArrayList<>();
        if (taskId == null) {
            List<UserStudyNote> allNotes = noteMapper.selectList(new LambdaQueryWrapper<UserStudyNote>()
                    .orderByDesc(UserStudyNote::getUpdatedAt));
            for (UserStudyNote note : allNotes) {
                String key = note.getNoteKey() == null ? "" : note.getNoteKey();
                if (isVaultCardKey(key)) {
                    continue;
                }
                String title = (note.getTitle() == null || note.getTitle().isBlank()) ? "手写笔记-" + note.getId() : note.getTitle().trim();
                String body = note.getContent() == null ? "" : note.getContent().trim();
                if (body.isBlank()) {
                    continue;
                }
                List<String> matchedKps = matchNoteKnowledgePoints(note, title, body, sub, kpByCode);
                referencedKps.addAll(matchedKps);
                String noteName = sanitize(title) + "-" + note.getId();
                noteLinks.add(noteName);

                StringBuilder noteMd = new StringBuilder();
                noteMd.append("---\n")
                        .append("type: study-note\n")
                        .append("subject: ").append(sub == null ? "all" : sub).append("\n")
                        .append("source: ").append(note.getSource() == null ? "handwriting" : note.getSource()).append("\n")
                        .append("tags: [zhiyue/note, zhiyue/handwriting]\n")
                        .append("updated: ").append(LocalDate.now()).append("\n")
                        .append("---\n\n")
                        .append("# ").append(title).append("\n\n")
                        .append("> 导航：[[知阅学习地图]] ｜ [[认知画像与7日攻坚处方]]\n\n");
                if (!matchedKps.isEmpty()) {
                    noteMd.append("## 自动关联知识点\n\n");
                    for (String code : matchedKps) {
                        noteMd.append("- [[").append(kpNoteName(code, kpByCode)).append("]]\n");
                    }
                    noteMd.append("\n");
                }
                noteMd.append(body).append("\n");
                out.add(toVaultFile("05-手写笔记/" + noteName + ".md", "05-手写笔记", noteName,
                        List.of("zhiyue/note", "zhiyue/handwriting"), noteMd.toString()));
            }
        }

        // 若选定单个学科但暂无试卷/只关联少量考点，自动补充本学科内置核心知识点（含先修图谱节点），
        // 避免切到其他学科后星图与知识点卡变空壳
        if (taskId == null && sub != null && referencedKps.size() < 24) {
            List<KnowledgePoint> subjectKps = new ArrayList<>();
            for (KnowledgePoint kp : kpByCode.values()) {
                if (sub.equals(kp.getSubject())) {
                    subjectKps.add(kp);
                }
            }
            subjectKps.sort((a, b) -> {
                boolean aLinked = !prereqsByKp.getOrDefault(a.getCode(), List.of()).isEmpty()
                        || !unlocksByKp.getOrDefault(a.getCode(), List.of()).isEmpty();
                boolean bLinked = !prereqsByKp.getOrDefault(b.getCode(), List.of()).isEmpty()
                        || !unlocksByKp.getOrDefault(b.getCode(), List.of()).isEmpty();
                if (aLinked != bLinked) {
                    return aLinked ? -1 : 1;
                }
                return String.valueOf(a.getCode()).compareTo(String.valueOf(b.getCode()));
            });
            for (KnowledgePoint kp : subjectKps) {
                if (referencedKps.size() >= 36) {
                    break;
                }
                String code = kp.getCode();
                if (code == null || code.isBlank()) {
                    continue;
                }
                referencedKps.add(code);
                for (String pre : prereqsByKp.getOrDefault(code, List.of())) {
                    if (referencedKps.size() >= 36) {
                        break;
                    }
                    KnowledgePoint preKp = kpByCode.get(pre);
                    if (preKp != null && sub.equals(preKp.getSubject())) {
                        referencedKps.add(pre);
                    }
                }
            }
        }

        Map<String, List<KpChunk>> chunksByKp = new HashMap<>();
        if (!referencedKps.isEmpty()) {
            for (KpChunk ch : chunkMapper.selectList(new LambdaQueryWrapper<KpChunk>()
                    .in(KpChunk::getKpCode, referencedKps))) {
                List<KpChunk> list = chunksByKp.computeIfAbsent(ch.getKpCode(), k -> new ArrayList<>());
                if (list.size() < 3) {
                    list.add(ch);
                }
            }
        }

        // 03-知识点星图（带双向先修链接，Obsidian Graph View 直接生成知识星图）
        List<String> kpLinks = new ArrayList<>();
        for (String kpCode : referencedKps) {
            KnowledgePoint kp = kpByCode.get(kpCode);
            String noteName = kpNoteName(kpCode, kpByCode);
            kpLinks.add(noteName);
            Mastery m = masteryByKp.get(kpCode);
            double score = m == null || m.getScore() == null ? 0.5 : m.getScore().doubleValue();
            List<KpChunk> chunks = chunksByKp.getOrDefault(kpCode, List.of());

            StringBuilder kpMd = new StringBuilder();
            kpMd.append("---\n")
                    .append("type: knowledge-point\n")
                    .append("kp_code: ").append(kpCode).append("\n")
                    .append("subject: ").append(kp != null ? kp.getSubject() : (sub == null ? "math_high" : sub)).append("\n")
                    .append("mastery: ").append(String.format("%.2f", score)).append("\n")
                    .append("tags: [zhiyue/kp, ").append(score < 0.65 ? "status/weak" : "status/mastered").append("]\n")
                    .append("---\n\n")
                    .append("# ").append(kp != null ? kp.getName() : kpCode).append("（").append(kpCode).append("）\n\n")
                    .append("- 当前掌握度：`").append(Math.round(score * 100)).append("%`\n")
                    .append("- 所属章节：").append(kp != null && kp.getChapter() != null ? kp.getChapter() : "核心专题").append("\n");

            List<String> pres = prereqsByKp.getOrDefault(kpCode, List.of());
            kpMd.append("- 前置依赖:: ");
            if (pres.isEmpty()) {
                kpMd.append("基础起点节点\n");
            } else {
                kpMd.append(String.join("、", pres.stream().map(c -> "[[" + kpNoteName(c, kpByCode) + "]]").toList())).append("\n");
            }
            List<String> nexts = unlocksByKp.getOrDefault(kpCode, List.of());
            kpMd.append("- 后续解锁:: ");
            if (nexts.isEmpty()) {
                kpMd.append("综合应用终端\n\n");
            } else {
                kpMd.append(String.join("、", nexts.stream().map(c -> "[[" + kpNoteName(c, kpByCode) + "]]").toList())).append("\n\n");
            }

            if (!chunks.isEmpty()) {
                kpMd.append("## 权威知识卡片\n\n");
                for (KpChunk ch : chunks) {
                    kpMd.append("> [!info] ").append(ch.getChunkCode()).append("\n")
                            .append("> ").append(ch.getContent() == null ? "" : ch.getContent().replace("\n", "\n> ")).append("\n\n");
                }
            }
            kpMd.append("<!-- zhiyue:user-notes-start -->\n## 个人笔记与拓展\n\n<!-- zhiyue:user-notes-end -->\n");
            out.add(toVaultFile("03-知识点星图/" + noteName + ".md", "03-知识点星图", noteName,
                    List.of("zhiyue/kp", score < 0.65 ? "status/weak" : "status/mastered"), kpMd.toString()));
        }

        // 04-个人画像（导出无需同步阻塞等待 LLM 画像短评）
        Map<String, Object> profile = profileService.overview(sub, false);
        out.add(buildProfileNote(sub, profile));

        // 00-MOC 总入口（放在列表最前面）
        VaultFile moc = buildMocNote(sub, taskLinks, mistakeLinks, kpLinks, noteLinks);
        List<VaultFile> ordered = new ArrayList<>();
        ordered.add(moc);
        ordered.addAll(out);
        return applyStoredNotes(ordered);
    }

    private VaultFile buildQuestionCard(ParseTask task, Question q, int seq, String noteTitle,
                                        List<String> kpCodes, Map<String, KnowledgePoint> kpByCode,
                                        QuestionAnalysis qa, List<VariantQuestion> variants,
                                        Map<String, List<String>> prereqsByKp) {
        // 小卷（≤4 题）也会给正确/未批改的题建卡片：这类题没有错因，不能写「待归因」
        boolean isMistake = "wrong".equals(q.getMarkType()) || "half".equals(q.getMarkType());
        String errType = !isMistake ? "无"
                : (qa != null && qa.getErrorType() != null && !qa.getErrorType().isBlank()
                        ? qa.getErrorType() : "待归因");
        StringBuilder md = new StringBuilder();
        md.append("---\n")
                .append("type: mistake-card\n")
                .append("subject: ").append(task.getSubject()).append("\n")
                .append("task_no: ").append(task.getTaskNo()).append("\n")
                .append("question_id: ").append(q.getId()).append("\n")
                .append("qid: Q").append(seq).append("\n")
                .append("mark: ").append(q.getMarkType() == null ? "none" : q.getMarkType()).append("\n")
                .append("error_type: ").append(errType).append("\n")
                .append("tags: [zhiyue/mistake, zhiyue/").append(task.getSubject());
        if (isMistake) {
            md.append(", error/").append(sanitize(errType));
        }
        md.append(", flashcard]\n")
                .append("---\n\n")
                .append("# Q").append(seq).append(" · ").append(noteTitle).append("\n\n")
                .append("> 来源：[[")
                .append(sanitize(task.getTaskNo() != null ? task.getTaskNo() : "TASK-" + task.getId()))
                .append("-试卷归档]] ｜ [[知阅学习地图]]\n\n")
                .append("## 题干\n\n")
                .append(q.getStem() == null ? "" : q.getStem()).append("\n\n");

        if (q.getAnswerText() != null && !q.getAnswerText().isBlank()) {
            md.append("## 原卷作答\n\n").append(q.getAnswerText()).append("\n\n");
        }

        md.append("## 关联考点与先修双链\n\n");
        for (String code : kpCodes) {
            md.append("- 核心考点：[[").append(kpNoteName(code, kpByCode)).append("]]\n");
            List<String> pres = prereqsByKp.getOrDefault(code, List.of());
            if (!pres.isEmpty()) {
                md.append("- 疑似先修根因：")
                        .append(String.join(" → ", pres.stream().map(c -> "[[" + kpNoteName(c, kpByCode) + "]]").toList()))
                        .append("\n");
            }
        }
        md.append("\n");

        if (qa != null) {
            md.append("## 双校验错因归因\n\n")
                    .append("- 错因分类：`").append(errType).append("`\n")
                    .append("- 归因与引用：`").append(JsonText.citations(qa.getCitationsJson())).append("`\n\n");
        }

        if (!variants.isEmpty()) {
            md.append("## 举一反三 · 同考点变式（适配 Obsidian 折叠复习）\n\n");
            int vi = 1;
            for (VariantQuestion v : variants) {
                md.append("**变式 ").append(vi++).append("**：").append(v.getStem()).append("\n\n")
                        .append("> [!tip]- 点击展开参考答案与解析\n")
                        .append("> **答案**：").append(v.getAnswer() == null ? "见解析" : v.getAnswer()).append("\n")
                        .append("> **解析**：").append(v.getExplanation() == null ? "" : v.getExplanation().replace("\n", "\n> ")).append("\n\n");
            }
        }

        md.append("<!-- zhiyue:user-notes-start -->\n## 我的复盘批注（增量同步保留区）\n\n<!-- zhiyue:user-notes-end -->\n");
        return toVaultFile("02-错题原子卡/" + noteTitle + ".md", "02-错题原子卡", noteTitle,
                List.of("zhiyue/mistake", "flashcard", "zhiyue/" + task.getSubject()), md.toString());
    }

    @SuppressWarnings("unchecked")
    private VaultFile buildProfileNote(String sub, Map<String, Object> profile) {
        Map<String, Object> arch = (Map<String, Object>) profile.get("archetype");
        List<Map<String, Object>> dims = (List<Map<String, Object>>) profile.get("dimensions");
        List<Map<String, Object>> plan = (List<Map<String, Object>>) profile.get("studyPlan");

        StringBuilder md = new StringBuilder();
        md.append("---\n")
                .append("type: learner-profile\n")
                .append("subject: ").append(sub == null ? "all" : sub).append("\n")
                .append("archetype: ").append(arch.get("title")).append("\n")
                .append("tags: [zhiyue/profile, metacognition]\n")
                .append("updated: ").append(LocalDate.now()).append("\n")
                .append("---\n\n")
                .append("# 个人认知画像与 7 日攻坚处方\n\n")
                .append("> 导航：[[知阅学习地图]]\n\n")
                .append("## 认知原型：**").append(arch.get("title")).append("**\n\n")
                .append("- 诊断特征：").append(arch.get("tagline")).append("\n")
                .append("- 核心策略：").append(arch.get("advice")).append("\n\n")
                .append("## 五维认知能力评估\n\n")
                .append("| 能力维度 | 得分 | 计算依据 |\n|---|---|---|\n");
        for (Map<String, Object> d : dims) {
            md.append("| ").append(d.get("name")).append(" | ").append(d.get("score")).append(" / 100 | ")
                    .append(d.get("basis")).append(" |\n");
        }
        md.append("\n## 7 日高杠杆提分处方\n\n");
        for (Map<String, Object> day : plan) {
            md.append("- [ ] **").append(day.get("day")).append(" · ").append(day.get("focus"))
                    .append("**（").append(day.get("estMinutes")).append(" min）：").append(day.get("action")).append("\n");
        }
        return toVaultFile("04-个人画像/认知画像与7日攻坚处方.md", "04-个人画像", "认知画像与7日攻坚处方",
                List.of("zhiyue/profile", "metacognition"), md.toString());
    }

    private boolean isVaultCardKey(String noteKey) {
        return noteKey.startsWith("00-MOC/")
                || noteKey.startsWith("01-试卷归档/")
                || noteKey.startsWith("02-错题原子卡/")
                || noteKey.startsWith("03-知识点星图/")
                || noteKey.startsWith("04-个人画像/")
                || noteKey.startsWith("05-手写笔记/");
    }

    private List<String> matchNoteKnowledgePoints(UserStudyNote note, String title, String body,
                                                  String sub, Map<String, KnowledgePoint> kpByCode) {
        List<String> matched = new ArrayList<>();
        if (note.getKpCode() != null && !note.getKpCode().isBlank() && kpByCode.containsKey(note.getKpCode().trim())) {
            matched.add(note.getKpCode().trim());
        }
        String haystack = (title + "\n" + body).toLowerCase();
        for (KnowledgePoint kp : kpByCode.values()) {
            if (matched.size() >= 3) {
                break;
            }
            if (sub != null && !sub.equals(kp.getSubject())) {
                continue;
            }
            String code = kp.getCode();
            String name = kp.getName();
            if (code == null || matched.contains(code) || name == null || name.trim().length() < 2) {
                continue;
            }
            if (haystack.contains(name.trim().toLowerCase())) {
                matched.add(code);
            }
        }
        return matched;
    }

    private VaultFile buildMocNote(String sub, List<String> taskLinks, List<String> mistakeLinks,
                                   List<String> kpLinks, List<String> noteLinks) {
        StringBuilder md = new StringBuilder();
        md.append("---\n")
                .append("type: moc\n")
                .append("subject: ").append(sub == null ? "all" : sub).append("\n")
                .append("tags: [zhiyue/moc, obsidian/vault]\n")
                .append("generated: ").append(LocalDate.now()).append("\n")
                .append("---\n\n")
                .append("# 知阅启思 · 个人第二大脑学习地图（MOC）\n\n")
                .append("> 将本 ZIP 解压至任意文件夹并用 **Obsidian → 打开本地仓库**，即可在 **关系图谱（Graph View）** 中直接浏览完整的「试卷 → 错题 → 知识点 → 先修根因」双链星图。\n\n")
                .append("## 核心入口\n\n")
                .append("- 个人画像与 7 日处方：[[认知画像与7日攻坚处方]]\n")
                .append("- 试卷归档：").append(taskLinks.size()).append(" 份\n")
                .append("- 错题原子卡：").append(mistakeLinks.size()).append(" 张（均带 `#flashcard` 标签）\n")
                .append("- 手写笔记：").append(noteLinks.size()).append(" 篇\n")
                .append("- 知识点星图节点：").append(kpLinks.size()).append(" 个\n\n");
        if (taskLinks.isEmpty() && !kpLinks.isEmpty()) {
            md.append("> 当前学科暂未上传个人试卷归档，下方已自动载入本学科核心知识点图谱与权威知识卡片；上传本学科试卷后将自动生成试卷归档与错题原子卡。\n\n");
        }
        md.append("## Obsidian Dataview 动态错题台账\n\n")
                .append("```dataview\n")
                .append("TABLE subject AS \"学科\", error_type AS \"错因\", mark AS \"批改\"\n")
                .append("FROM #zhiyue/mistake\n")
                .append("SORT file.mtime DESC\n")
                .append("```\n\n")
                .append("## 试卷归档列表\n\n");
        for (String l : taskLinks) {
            md.append("- [[").append(l).append("]]\n");
        }
        if (!noteLinks.isEmpty()) {
            md.append("\n## 手写笔记索引\n\n");
            for (String l : noteLinks) {
                md.append("- [[").append(l).append("]]\n");
            }
        }
        md.append("\n## 知识点星图索引\n\n");
        for (String l : kpLinks) {
            md.append("- [[").append(l).append("]]\n");
        }
        return toVaultFile("00-MOC/知阅学习地图.md", "00-MOC", "知阅学习地图",
                List.of("zhiyue/moc", "obsidian/vault"), md.toString());
    }

    private VaultFile toVaultFile(String path, String folder, String title, List<String> tags, String content) {
        Set<String> links = new LinkedHashSet<>();
        Matcher m = WIKILINK_RE.matcher(content);
        while (m.find()) {
            links.add(m.group(1));
        }
        return new VaultFile(path, folder, title, tags, new ArrayList<>(links), content);
    }

    private String kpNoteName(String code, Map<String, KnowledgePoint> kpByCode) {
        KnowledgePoint kp = kpByCode.get(code);
        return sanitize(kp != null ? (code + "-" + kp.getName()) : code);
    }

    private String sanitize(String raw) {
        if (raw == null || raw.isBlank()) {
            return "untitled";
        }
        String cleaned = raw.replaceAll("[\\\\/:*?\"<>|\\s]+", "-").replaceAll("-+", "-").replaceAll("^-|-$", "");
        if (cleaned.isBlank() || ".".equals(cleaned) || "..".equals(cleaned)) {
            return "untitled";
        }
        return cleaned.length() > 60 ? cleaned.substring(0, 60) : cleaned;
    }

    private record VaultFile(
            String path,
            String folder,
            String title,
            List<String> tags,
            List<String> wikilinks,
            String content
    ) {}
}
