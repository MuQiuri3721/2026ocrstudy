package com.zhiyue.common;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;

import java.util.ArrayList;
import java.util.List;

/** 把归因结果里的 JSON 字段转成人能读的文字，避免直接 dump 原始 JSON。 */
public final class JsonText {

    private static final ObjectMapper MAPPER = new ObjectMapper();

    private JsonText() {
    }

    /** 引用：c1 → CHK-0031、CHK-0032；c2 → CHK-0040 */
    public static String citations(String json) {
        if (json == null || json.isBlank() || "[]".equals(json.trim())) {
            return "无";
        }
        try {
            JsonNode root = MAPPER.readTree(json);
            if (!root.isArray()) {
                return json;
            }
            List<String> claims = new ArrayList<>();
            for (JsonNode item : root) {
                String claimId = item.path("claim_id").asText("");
                List<String> codes = new ArrayList<>();
                JsonNode codeNode = item.path("chunk_codes");
                if (codeNode.isArray()) {
                    for (JsonNode code : codeNode) {
                        codes.add(code.asText());
                    }
                }
                String left = claimId.isBlank() ? "结论" : claimId;
                String right = codes.isEmpty() ? "未引用卡片" : String.join("、", codes);
                claims.add(left + " → " + right);
            }
            return claims.isEmpty() ? "无" : String.join("；", claims);
        } catch (Exception ex) {
            return json;
        }
    }

    /** 先修根因：PHY-H-MECH-001 ← PHY-H-MECH-000（取 code，可带掌握度） */
    public static String rootCause(String json) {
        if (json == null || json.isBlank() || "[]".equals(json.trim())) {
            return "未识别到更前置的薄弱点";
        }
        try {
            JsonNode root = MAPPER.readTree(json);
            if (!root.isArray()) {
                return json;
            }
            List<String> chains = new ArrayList<>();
            for (JsonNode item : root) {
                String code = item.path("code").asText("");
                if (code.isBlank()) {
                    continue;
                }
                JsonNode mastery = item.get("mastery");
                chains.add(mastery == null ? code : code + "（掌握度 " + Math.round(mastery.asDouble() * 100) + "%）");
            }
            return chains.isEmpty() ? "未识别到更前置的薄弱点" : String.join(" ← ", chains);
        } catch (Exception ex) {
            return json;
        }
    }
}
