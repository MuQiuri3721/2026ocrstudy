package com.zhiyue;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;

/**
 * 租户拦截器会给 16 张业务表追加 user_id = ?，若没有二级索引，每次查询都是全表扫描。
 * 这个用例守住「索引不能被后续改表误删」这条底线。
 */
@SpringBootTest(properties = {
        "spring.datasource.url=jdbc:h2:mem:schema_index;MODE=MySQL;DATABASE_TO_LOWER=TRUE;DB_CLOSE_DELAY=-1",
        "app.storage.root=${java.io.tmpdir}/zhiyue-schema-index-uploads",
        "app.task-guard.enabled=false"
})
@ActiveProfiles("demo")
class SchemaIndexTest {

    private static final List<String> REQUIRED = List.of(
            "IDX_PARSE_TASK_USER",
            "IDX_PARSE_TASK_STATUS",
            "IDX_QUESTION_TASK",
            "IDX_QUESTION_USER_TASK",
            "IDX_QA_QUESTION",
            "IDX_QA_TASK",
            "IDX_QKP_QUESTION",
            "IDX_VARIANT_QUESTION",
            "IDX_DOC_PAGE_TASK",
            "IDX_MASTERY_SNAPSHOT_USER_TIME",
            "IDX_REVIEW_ITEM_DUE",
            "IDX_FILE_RECORD_USER",
            "IDX_SOCRATIC_QUESTION",
            "IDX_ANALYSIS_RESULT_TASK",
            "IDX_CHAT_MESSAGE_THREAD",
            "IDX_CHAT_THREAD_USER_UPDATED"
    );

    @Autowired
    private JdbcTemplate jdbc;

    @Test
    void hotQueryIndexesExist() {
        // DATABASE_TO_LOWER=TRUE，schema/索引名都是小写，这里统一转大写作比较
        List<String> existing = jdbc.queryForList("SELECT INDEX_NAME FROM INFORMATION_SCHEMA.INDEXES", String.class)
                .stream()
                .map(name -> name.toUpperCase(java.util.Locale.ROOT))
                .toList();

        assertThat(existing).isNotEmpty();
        for (String name : REQUIRED) {
            assertThat(existing)
                    .as("索引 %s 缺失（会让 user_id/task_id 查询退化为全表扫描）", name)
                    .contains(name);
        }
    }

    @Test
    void hotQueryUsesIndex() {
        String plan = jdbc.queryForObject(
                "EXPLAIN SELECT * FROM question WHERE user_id = 1 AND task_id = 1 ORDER BY id DESC",
                String.class);
        assertThat(plan.toUpperCase(java.util.Locale.ROOT))
                .as("查询计划没有命中索引，索引形同虚设: %s", plan)
                .contains("IDX_QUESTION");
    }
}
