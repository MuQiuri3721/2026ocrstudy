CREATE TABLE IF NOT EXISTS sys_user (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  username VARCHAR(50) NOT NULL UNIQUE,
  password VARCHAR(100) NOT NULL,
  email VARCHAR(100) UNIQUE,
  phone VARCHAR(20) UNIQUE,
  nickname VARCHAR(50),
  status INT DEFAULT 1,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS subject_config (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  subject_code VARCHAR(32) NOT NULL UNIQUE,
  subject_name VARCHAR(64) NOT NULL,
  stage VARCHAR(20) DEFAULT 'high',
  category VARCHAR(20) DEFAULT 'K12',
  kp_count INT DEFAULT 0,
  chunk_count INT DEFAULT 0,
  edge_count INT DEFAULT 0,
  has_math_formula INT DEFAULT 0,
  description VARCHAR(255),
  source_license VARCHAR(100),
  index_path VARCHAR(255),
  prompt_version VARCHAR(20),
  question_regex VARCHAR(255),
  enabled INT DEFAULT 1,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS file_record (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  original_name VARCHAR(255),
  storage_path VARCHAR(500),
  ext VARCHAR(20),
  mime VARCHAR(100),
  size BIGINT,
  page_count INT,
  sha256 VARCHAR(64),
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS parse_task (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  task_no VARCHAR(32) NOT NULL UNIQUE,
  trace_id VARCHAR(64),
  user_id BIGINT NOT NULL,
  file_id BIGINT,
  subject VARCHAR(32),
  page_range VARCHAR(32),
  status VARCHAR(20),
  stage VARCHAR(20),
  progress INT DEFAULT 0,
  retry_count INT DEFAULT 0,
  idempotent_key VARCHAR(64),
  pipeline_version VARCHAR(20),
  error_msg VARCHAR(500),
  deleted INT DEFAULT 0,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  finished_at TIMESTAMP
);

CREATE TABLE IF NOT EXISTS doc_page (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  task_id BIGINT NOT NULL,
  page_no INT,
  raw_image_path VARCHAR(500),
  processed_image_path VARCHAR(500),
  layout_type VARCHAR(20),
  raw_width INT,
  raw_height INT,
  processed_width INT,
  processed_height INT,
  avg_confidence DECIMAL(4,3),
  -- 文件型 H2 跨重启复用同一份库，种子必须靠唯一键去重（INSERT IGNORE 才会生效）
  CONSTRAINT uk_doc_page_task_page UNIQUE (task_id, page_no)
);

CREATE TABLE IF NOT EXISTS question (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  task_id BIGINT NOT NULL,
  page_id BIGINT,
  qid VARCHAR(20),
  bbox VARCHAR(2000),
  bbox_coord VARCHAR(12),
  stem VARCHAR(4000),
  original_stem VARCHAR(4000),
  options VARCHAR(2000),
  answer_text VARCHAR(2000),
  original_answer VARCHAR(2000),
  mark_type VARCHAR(20),
  score DECIMAL(4,1),
  full_score DECIMAL(4,1),
  difficulty DECIMAL(3,2),
  ocr_confidence DECIMAL(4,3),
  needs_review INT DEFAULT 0,
  is_reviewed INT DEFAULT 0,
  reviewed_at TIMESTAMP,
  source VARCHAR(20),
  vlm_candidate_stem VARCHAR(4000),
  vlm_candidate_answer VARCHAR(2000),
  review_reason VARCHAR(32),
  vlm_edit_ratio DECIMAL(4,3)
);

-- 幂等补列：CREATE TABLE IF NOT EXISTS 不会给既有表加新列，
-- 老库（首次建表早于本次改动的 H2 文件库）必须靠这段 ALTER 升级，
-- 否则回调落库会因缺列报 500，任务卡在 GENERATING。
ALTER TABLE question ADD COLUMN IF NOT EXISTS vlm_candidate_stem VARCHAR(4000);
ALTER TABLE question ADD COLUMN IF NOT EXISTS vlm_candidate_answer VARCHAR(2000);
ALTER TABLE question ADD COLUMN IF NOT EXISTS review_reason VARCHAR(32);
ALTER TABLE question ADD COLUMN IF NOT EXISTS vlm_edit_ratio DECIMAL(4,3);

CREATE TABLE IF NOT EXISTS knowledge_point (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  code VARCHAR(32) NOT NULL UNIQUE,
  subject VARCHAR(32),
  stage VARCHAR(20),
  name VARCHAR(200),
  chapter VARCHAR(200),
  exam_weight DECIMAL(3,2),
  mastery_standard VARCHAR(2000),
  curriculum_ref VARCHAR(200),
  parent_code VARCHAR(32)
);

CREATE TABLE IF NOT EXISTS kp_dependency (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  prerequisite_id VARCHAR(32),
  topic_id VARCHAR(32),
  edge_type VARCHAR(10),
  UNIQUE (prerequisite_id, topic_id, edge_type)
);

CREATE TABLE IF NOT EXISTS question_kp (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  question_id BIGINT NOT NULL,
  kp_code VARCHAR(32),
  confidence DECIMAL(4,3),
  CONSTRAINT uk_question_kp UNIQUE (question_id, kp_code)
);

CREATE TABLE IF NOT EXISTS kp_chunk (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  chunk_code VARCHAR(32) NOT NULL UNIQUE,
  kp_code VARCHAR(32),
  content VARCHAR(4000),
  chunk_type VARCHAR(20),
  source VARCHAR(200)
);

CREATE TABLE IF NOT EXISTS analysis_result (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  task_id BIGINT,
  summary VARCHAR(4000),
  weak_points VARCHAR(4000),
  vlm_trigger_rate DECIMAL(5,4),
  citation_violation_rate DECIMAL(5,4),
  refusal_rate DECIMAL(5,4),
  model VARCHAR(50),
  prompt_ver VARCHAR(20),
  token_in INT,
  token_out INT,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  -- 一个任务只保留一份归因结果；否则文件库每次重启都会追加一份，selectOne 直接报 TooManyResults
  CONSTRAINT uk_analysis_task UNIQUE (task_id)
);

CREATE TABLE IF NOT EXISTS question_analysis (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  task_id BIGINT NOT NULL,
  question_id BIGINT NOT NULL,
  error_type VARCHAR(32),
  claims_json VARCHAR(4000),
  citations_json VARCHAR(4000),
  root_cause_chain VARCHAR(4000),
  min_support_sim DECIMAL(4,3),
  is_refused INT DEFAULT 0,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS variant_question (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  task_id BIGINT NOT NULL,
  question_id BIGINT NOT NULL,
  kp_code VARCHAR(32),
  difficulty DECIMAL(3,2),
  stem VARCHAR(4000),
  options VARCHAR(2000),
  answer VARCHAR(2000),
  explanation VARCHAR(4000),
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS mastery (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  kp_code VARCHAR(32),
  score DECIMAL(4,3),
  evidence DECIMAL(6,2),
  evidence_status VARCHAR(20),
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT uk_mastery UNIQUE (user_id, kp_code)
);

CREATE TABLE IF NOT EXISTS mastery_snapshot (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  task_id BIGINT,
  kp_code VARCHAR(32),
  exam_score DECIMAL(4,3),
  mastery_before DECIMAL(4,3),
  mastery_after DECIMAL(4,3),
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT uk_snapshot_task_kp UNIQUE (user_id, task_id, kp_code)
);

CREATE TABLE IF NOT EXISTS review_item (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  question_id BIGINT NOT NULL,
  state VARCHAR(20),
  stability DECIMAL(8,3),
  difficulty DECIMAL(6,3),
  due_at TIMESTAMP,
  last_review TIMESTAMP,
  last_rating INT,
  reps INT DEFAULT 0,
  lapses INT DEFAULT 0,
  CONSTRAINT uk_review UNIQUE (user_id, question_id)
);

CREATE TABLE IF NOT EXISTS task_dead_letter (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  task_id BIGINT NOT NULL,
  trace_id VARCHAR(64),
  stage VARCHAR(20),
  error_stack VARCHAR(2000),
  payload VARCHAR(2000),
  retry_count INT DEFAULT 0,
  resolved INT DEFAULT 0,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS user_study_note (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  note_key VARCHAR(255) NOT NULL,
  kp_code VARCHAR(32),
  question_id BIGINT,
  title VARCHAR(255),
  content CLOB,
  source VARCHAR(32) DEFAULT 'obsidian',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT uk_user_note UNIQUE (user_id, note_key)
);

CREATE TABLE IF NOT EXISTS socratic_message (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  question_id BIGINT NOT NULL,
  role VARCHAR(16) NOT NULL,
  step INT DEFAULT 1,
  content CLOB,
  question_prompt CLOB,
  citations_json CLOB,
  spoiler_free INT DEFAULT 1,
  model VARCHAR(64),
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS study_plan_checkin (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  subject VARCHAR(32) NOT NULL,
  plan_day INT NOT NULL,
  checked INT DEFAULT 0,
  note VARCHAR(500),
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT uk_user_subject_day UNIQUE (user_id, subject, plan_day)
);

CREATE TABLE IF NOT EXISTS chat_thread (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  title VARCHAR(120) NOT NULL,
  mode VARCHAR(16) NOT NULL,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS chat_message (
  id BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id BIGINT NOT NULL,
  thread_id BIGINT NOT NULL,
  role VARCHAR(16) NOT NULL,
  content CLOB NOT NULL,
  mode VARCHAR(16),
  model VARCHAR(64),
  citations_json CLOB,
  grounded INT DEFAULT 0,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ===== 二级索引：租户拦截器会给 16 张表追加 user_id=?，没有索引等于全表扫描 =====
CREATE INDEX IF NOT EXISTS idx_parse_task_user ON parse_task (user_id, id);
CREATE INDEX IF NOT EXISTS idx_parse_task_status ON parse_task (user_id, status);
CREATE INDEX IF NOT EXISTS idx_question_task ON question (task_id, id);
CREATE INDEX IF NOT EXISTS idx_question_user_task ON question (user_id, task_id);
CREATE INDEX IF NOT EXISTS idx_qa_question ON question_analysis (question_id);
CREATE INDEX IF NOT EXISTS idx_qa_task ON question_analysis (task_id);
CREATE INDEX IF NOT EXISTS idx_qkp_question ON question_kp (question_id);
CREATE INDEX IF NOT EXISTS idx_variant_question ON variant_question (question_id);
CREATE INDEX IF NOT EXISTS idx_doc_page_task ON doc_page (task_id, page_no);
CREATE INDEX IF NOT EXISTS idx_mastery_snapshot_user_time ON mastery_snapshot (user_id, created_at);
CREATE INDEX IF NOT EXISTS idx_review_item_due ON review_item (user_id, due_at);
CREATE INDEX IF NOT EXISTS idx_file_record_user ON file_record (user_id, id);
CREATE INDEX IF NOT EXISTS idx_socratic_question ON socratic_message (question_id, id);
CREATE INDEX IF NOT EXISTS idx_analysis_result_task ON analysis_result (task_id);
-- 会话消息按 thread_id 拉取、会话列表按 user_id + updated_at 排序，缺索引就是全表扫
CREATE INDEX IF NOT EXISTS idx_chat_message_thread ON chat_message (thread_id, id);
CREATE INDEX IF NOT EXISTS idx_chat_thread_user_updated ON chat_thread (user_id, updated_at);

-- 幂等键：题目、归因、题目-知识点
CREATE UNIQUE INDEX IF NOT EXISTS uk_question_task_qid ON question (task_id, qid);
CREATE UNIQUE INDEX IF NOT EXISTS uk_analysis_question ON question_analysis (question_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_question_kp_user ON question_kp (user_id, question_id, kp_code);
