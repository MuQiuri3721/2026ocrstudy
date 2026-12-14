package com.zhiyue.config;

import com.baomidou.mybatisplus.annotation.DbType;
import com.baomidou.mybatisplus.extension.plugins.MybatisPlusInterceptor;
import com.baomidou.mybatisplus.extension.plugins.handler.TenantLineHandler;
import com.baomidou.mybatisplus.extension.plugins.inner.PaginationInnerInterceptor;
import com.baomidou.mybatisplus.extension.plugins.inner.TenantLineInnerInterceptor;
import com.zhiyue.common.UserContext;
import net.sf.jsqlparser.expression.Expression;
import net.sf.jsqlparser.expression.LongValue;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.util.Locale;
import java.util.Set;

@Configuration
public class MybatisPlusConfig {

    /** 16 张用户业务表：必须自动注入 user_id 条件 */
    static final Set<String> TENANT_TABLES = Set.of(
            "file_record",
            "parse_task",
            "doc_page",
            "question",
            "question_kp",
            "analysis_result",
            "question_analysis",
            "variant_question",
            "mastery",
            "mastery_snapshot",
            "review_item",
            "user_study_note",
            "socratic_message",
            "study_plan_checkin",
            "chat_thread",
            "chat_message"
    );

    @Bean
    public SlowSqlInterceptor slowSqlInterceptor() {
        return new SlowSqlInterceptor();
    }

    @Bean
    public MybatisPlusInterceptor mybatisPlusInterceptor() {
        MybatisPlusInterceptor interceptor = new MybatisPlusInterceptor();
        interceptor.addInnerInterceptor(new TenantLineInnerInterceptor(new TenantLineHandler() {
            @Override
            public Expression getTenantId() {
                Long userId = UserContext.getUserId();
                return new LongValue(userId == null ? -1L : userId);
            }

            @Override
            public String getTenantIdColumn() {
                return "user_id";
            }

            @Override
            public boolean ignoreTable(String tableName) {
                if (UserContext.isTenantIgnored()) {
                    return true;
                }
                return !TENANT_TABLES.contains(tableName.toLowerCase(Locale.ROOT));
            }
        }));
        interceptor.addInnerInterceptor(new PaginationInnerInterceptor(DbType.MYSQL));
        return interceptor;
    }
}
