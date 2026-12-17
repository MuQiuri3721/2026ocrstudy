-- 知阅启思 · 幂等数据库迁移脚本（老库升级用）
-- 版本：v1.0  生成于 2026-12-17
--
-- 背景：deploy/init.sql 用 CREATE TABLE IF NOT EXISTS 建表，二级索引用普通 CREATE INDEX，
--       在 2026-12-16 之前创建的既有库上重跑会直接报错；新增列也不会自动补齐。
--       实际事故：question 表缺 vlm_candidate_* 等 4 列 → 回调落库 SQL 报错 500 →
--       解析任务卡在 GENERATING、数据不落库、导出接口全部失败。
--
-- 本脚本可重复执行：只补缺失的列与索引，不改动已有数据。
-- 用法：mysql --default-character-set=utf8mb4 -uroot -p zhiyue_qisi < deploy/migrate.sql

USE zhiyue_qisi;
SET NAMES utf8mb4;

DELIMITER $$

DROP PROCEDURE IF EXISTS zhiyue_ensure_column$$
CREATE PROCEDURE zhiyue_ensure_column(
  IN p_table VARCHAR(64), IN p_column VARCHAR(64), IN p_definition VARCHAR(512)
)
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM information_schema.columns
     WHERE table_schema = DATABASE() AND table_name = p_table AND column_name = p_column
  ) THEN
    SET @ddl = CONCAT('ALTER TABLE `', p_table, '` ADD COLUMN `', p_column, '` ', p_definition);
    PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
    SELECT CONCAT('[migrate] 已补列 ', p_table, '.', p_column) AS applied;
  END IF;
END$$

DROP PROCEDURE IF EXISTS zhiyue_ensure_index$$
CREATE PROCEDURE zhiyue_ensure_index(
  IN p_index VARCHAR(64), IN p_table VARCHAR(64), IN p_columns VARCHAR(512)
)
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM information_schema.statistics
     WHERE table_schema = DATABASE() AND table_name = p_table AND index_name = p_index
  ) THEN
    SET @ddl = CONCAT('CREATE INDEX `', p_index, '` ON `', p_table, '` (', p_columns, ')');
    PREPARE stmt FROM @ddl; EXECUTE stmt; DEALLOCATE PREPARE stmt;
    SELECT CONCAT('[migrate] 已补索引 ', p_index) AS applied;
  END IF;
END$$

DELIMITER ;

-- 1) 补齐 2026-12-16「精档单题精读同时抽取手写作答」引入的校对列
CALL zhiyue_ensure_column('question', 'vlm_candidate_stem', 'TEXT');
CALL zhiyue_ensure_column('question', 'vlm_candidate_answer', 'TEXT');
CALL zhiyue_ensure_column('question', 'review_reason', 'VARCHAR(32)');
CALL zhiyue_ensure_column('question', 'vlm_edit_ratio', 'DECIMAL(4,3)');

-- 2) 补齐二级索引（init.sql 里是普通 CREATE INDEX，老库重跑会 Duplicate key name）
CALL zhiyue_ensure_index('idx_parse_task_user', 'parse_task', 'user_id, id');
CALL zhiyue_ensure_index('idx_parse_task_status', 'parse_task', 'user_id, status');
CALL zhiyue_ensure_index('idx_question_task', 'question', 'task_id, id');
CALL zhiyue_ensure_index('idx_question_user_task', 'question', 'user_id, task_id');
CALL zhiyue_ensure_index('idx_qa_question', 'question_analysis', 'question_id');
CALL zhiyue_ensure_index('idx_qa_task', 'question_analysis', 'task_id');
CALL zhiyue_ensure_index('idx_qkp_question', 'question_kp', 'question_id');
CALL zhiyue_ensure_index('idx_variant_question', 'variant_question', 'question_id');
CALL zhiyue_ensure_index('idx_doc_page_task', 'doc_page', 'task_id, page_no');
CALL zhiyue_ensure_index('idx_mastery_snapshot_user_time', 'mastery_snapshot', 'user_id, created_at');
CALL zhiyue_ensure_index('idx_review_item_due', 'review_item', 'user_id, due_at');
CALL zhiyue_ensure_index('idx_file_record_user', 'file_record', 'user_id, id');
CALL zhiyue_ensure_index('idx_socratic_question', 'socratic_message', 'question_id, id');
CALL zhiyue_ensure_index('idx_analysis_result_task', 'analysis_result', 'task_id');

DROP PROCEDURE IF EXISTS zhiyue_ensure_column;
DROP PROCEDURE IF EXISTS zhiyue_ensure_index;

-- 迁移完成
