-- 知阅启思 数据库初始化脚本
-- 版本：v2.0  对应《05-开发计划书》第四章
-- 字符集：utf8mb4  时区：Asia/Shanghai

SET NAMES utf8mb4;

CREATE DATABASE IF NOT EXISTS zhiyue_qisi
  DEFAULT CHARACTER SET utf8mb4
  DEFAULT COLLATE utf8mb4_0900_ai_ci;

USE zhiyue_qisi;

SET NAMES utf8mb4;
SET time_zone = '+08:00';

-- 1. 用户表
CREATE TABLE IF NOT EXISTS sys_user (
  id          BIGINT PRIMARY KEY AUTO_INCREMENT,
  username    VARCHAR(50)  NOT NULL UNIQUE,
  password    VARCHAR(100) NOT NULL,
  email       VARCHAR(100) UNIQUE COMMENT '邮箱可选，用于找回与通知',
  phone       VARCHAR(20)  UNIQUE COMMENT '手机号，短信验证码登录/注册',
  nickname    VARCHAR(50),
  status      TINYINT DEFAULT 1,
  created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
  updated_at  DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用户';

-- 2. 学科配置表
CREATE TABLE IF NOT EXISTS subject_config (
  id                BIGINT PRIMARY KEY AUTO_INCREMENT,
  subject_code      VARCHAR(32) NOT NULL UNIQUE,
  subject_name      VARCHAR(64) NOT NULL,
  stage             VARCHAR(20) DEFAULT 'high',
  category          VARCHAR(20) DEFAULT 'K12',
  kp_count          INT DEFAULT 0,
  chunk_count       INT DEFAULT 0,
  edge_count        INT DEFAULT 0,
  has_math_formula  TINYINT DEFAULT 0,
  description       VARCHAR(255),
  source_license    VARCHAR(100),
  index_path        VARCHAR(255) NOT NULL,
  prompt_version    VARCHAR(20) DEFAULT 'v1',
  question_regex    VARCHAR(255),
  enabled           TINYINT DEFAULT 1,
  created_at        DATETIME DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='学科配置';

-- 3. 文件表
CREATE TABLE IF NOT EXISTS file_record (
  id            BIGINT PRIMARY KEY AUTO_INCREMENT,
  user_id       BIGINT NOT NULL,
  original_name VARCHAR(255),
  storage_path  VARCHAR(500) NOT NULL,
  ext           VARCHAR(20),
  mime          VARCHAR(100),
  size          BIGINT,
  page_count    INT DEFAULT 1,
  sha256        CHAR(64) NOT NULL,
  created_at    DATETIME DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_user (user_id),
  INDEX idx_user_hash (user_id, sha256)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='文件';

-- 4. 任务表
CREATE TABLE IF NOT EXISTS parse_task (
  id               BIGINT PRIMARY KEY AUTO_INCREMENT,
  task_no          VARCHAR(32) NOT NULL UNIQUE,
  trace_id         VARCHAR(64) NOT NULL,
  user_id          BIGINT NOT NULL,
  file_id          BIGINT NOT NULL,
  subject          VARCHAR(32) DEFAULT 'math_high',
  page_range       VARCHAR(32) DEFAULT '1-10',
  status           VARCHAR(20) NOT NULL DEFAULT 'CREATED',
  stage            VARCHAR(20),
  progress         TINYINT DEFAULT 0,
  retry_count      INT DEFAULT 0,
  idempotent_key   CHAR(64) NOT NULL,
  pipeline_version VARCHAR(20) DEFAULT 'v1',
  error_msg        VARCHAR(500),
  deleted          TINYINT DEFAULT 0,
  created_at       DATETIME DEFAULT CURRENT_TIMESTAMP,
  updated_at       DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  finished_at      DATETIME,
  INDEX idx_user_idem (user_id, idempotent_key, deleted, status),
  INDEX idx_user_status (user_id, status, deleted),
  INDEX idx_trace (trace_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='解析任务';

-- 5. 页面表
CREATE TABLE IF NOT EXISTS doc_page (
  id                   BIGINT PRIMARY KEY AUTO_INCREMENT,
  user_id              BIGINT NOT NULL,
  task_id              BIGINT NOT NULL,
  page_no              INT NOT NULL,
  raw_image_path       VARCHAR(500),
  processed_image_path VARCHAR(500),
  layout_type          VARCHAR(20) DEFAULT 'single_column',
  raw_width            INT,
  raw_height           INT,
  processed_width      INT,
  processed_height     INT,
  avg_confidence       DECIMAL(4,3),
  UNIQUE KEY uk_doc_page_task_page (task_id, page_no),
  INDEX idx_user_task (user_id, task_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='页面';

-- 6. 题目表
CREATE TABLE IF NOT EXISTS question (
  id              BIGINT PRIMARY KEY AUTO_INCREMENT,
  user_id         BIGINT NOT NULL,
  task_id         BIGINT NOT NULL,
  page_id         BIGINT NOT NULL,
  qid             VARCHAR(20),
  bbox            JSON,
  bbox_coord      VARCHAR(12) DEFAULT 'processed',
  stem            TEXT,
  original_stem   TEXT,
  options         JSON,
  answer_text     TEXT,
  original_answer TEXT,
  mark_type       VARCHAR(20) DEFAULT 'none',
  score           DECIMAL(4,1),
  full_score      DECIMAL(4,1),
  difficulty      DECIMAL(3,2) DEFAULT 1.00,
  ocr_confidence  DECIMAL(4,3),
  needs_review       TINYINT DEFAULT 0,
  is_reviewed        TINYINT DEFAULT 0,
  reviewed_at        DATETIME,
  source             VARCHAR(20),
  vlm_candidate_stem   TEXT,
  vlm_candidate_answer TEXT,
  review_reason        VARCHAR(32),
  vlm_edit_ratio       DECIMAL(4,3),
  UNIQUE KEY uk_question_task_qid (task_id, qid),
  INDEX idx_user_task (user_id, task_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='题目';

-- 7. 知识点表
CREATE TABLE IF NOT EXISTS knowledge_point (
  id               BIGINT PRIMARY KEY AUTO_INCREMENT,
  code             VARCHAR(32) NOT NULL UNIQUE,
  subject          VARCHAR(32) NOT NULL DEFAULT 'math_high',
  stage            VARCHAR(20),
  name             VARCHAR(200) NOT NULL,
  chapter          VARCHAR(200),
  exam_weight      DECIMAL(3,2) DEFAULT 1.00,
  mastery_standard TEXT,
  curriculum_ref   VARCHAR(200),
  parent_code      VARCHAR(32),
  INDEX idx_subject (subject)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='知识点';

-- 8. 知识点先修关系表
CREATE TABLE IF NOT EXISTS kp_dependency (
  id              BIGINT PRIMARY KEY AUTO_INCREMENT,
  prerequisite_id VARCHAR(32) NOT NULL,
  topic_id        VARCHAR(32) NOT NULL,
  edge_type       VARCHAR(10) DEFAULT 'hard',
  UNIQUE KEY uk_edge (prerequisite_id, topic_id, edge_type),
  INDEX idx_topic (topic_id),
  INDEX idx_pre (prerequisite_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='先修关系';

-- 9. 题目-知识点映射表
CREATE TABLE IF NOT EXISTS question_kp (
  id          BIGINT PRIMARY KEY AUTO_INCREMENT,
  user_id     BIGINT NOT NULL,
  question_id BIGINT NOT NULL,
  kp_code     VARCHAR(32) NOT NULL,
  confidence  DECIMAL(4,3),
  UNIQUE KEY uk_question_kp (user_id, question_id, kp_code),
  INDEX idx_kp (kp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='题目知识点映射';

-- 10. 知识卡片表
CREATE TABLE IF NOT EXISTS kp_chunk (
  id         BIGINT PRIMARY KEY AUTO_INCREMENT,
  chunk_code VARCHAR(32) NOT NULL UNIQUE,
  kp_code    VARCHAR(32) NOT NULL,
  content    TEXT NOT NULL,
  chunk_type VARCHAR(20),
  source     VARCHAR(200),
  INDEX idx_kp (kp_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='知识卡片';

-- 11. 整卷分析汇总表
CREATE TABLE IF NOT EXISTS analysis_result (
  id                      BIGINT PRIMARY KEY AUTO_INCREMENT,
  user_id                 BIGINT NOT NULL,
  task_id                 BIGINT NOT NULL UNIQUE,
  summary                 TEXT,
  weak_points             JSON,
  vlm_trigger_rate        DECIMAL(5,4) DEFAULT 0,
  citation_violation_rate DECIMAL(5,4) DEFAULT 0,
  refusal_rate            DECIMAL(5,4) DEFAULT 0,
  model                   VARCHAR(50),
  prompt_ver              VARCHAR(20),
  token_in                INT DEFAULT 0,
  token_out               INT DEFAULT 0,
  created_at              DATETIME DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_user_task (user_id, task_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='整卷分析';

-- 12. 单题归因与溯源表
CREATE TABLE IF NOT EXISTS question_analysis (
  id               BIGINT PRIMARY KEY AUTO_INCREMENT,
  user_id          BIGINT NOT NULL,
  task_id          BIGINT NOT NULL,
  question_id      BIGINT NOT NULL UNIQUE,
  error_type       VARCHAR(32),
  claims_json      JSON,
  citations_json   JSON,
  root_cause_chain JSON,
  min_support_sim  DECIMAL(4,3),
  is_refused       TINYINT DEFAULT 0,
  created_at       DATETIME DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_user_task (user_id, task_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='单题归因';

-- 13. 变式题表
CREATE TABLE IF NOT EXISTS variant_question (
  id             BIGINT PRIMARY KEY AUTO_INCREMENT,
  user_id        BIGINT NOT NULL,
  task_id        BIGINT NOT NULL,
  question_id    BIGINT NOT NULL,
  kp_code        VARCHAR(32) NOT NULL,
  difficulty     DECIMAL(3,2) DEFAULT 1.00,
  stem           TEXT NOT NULL,
  options        JSON,
  answer         TEXT NOT NULL,
  explanation    TEXT,
  created_at     DATETIME DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_user_q (user_id, question_id),
  INDEX idx_user_task (user_id, task_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='变式题';

-- 14. 掌握度当前状态表
CREATE TABLE IF NOT EXISTS mastery (
  id              BIGINT PRIMARY KEY AUTO_INCREMENT,
  user_id         BIGINT NOT NULL,
  kp_code         VARCHAR(32) NOT NULL,
  score           DECIMAL(4,3) NOT NULL,
  evidence        DECIMAL(6,2) DEFAULT 0,
  evidence_status VARCHAR(20) DEFAULT 'insufficient',
  updated_at      DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uk_user_kp (user_id, kp_code),
  INDEX idx_user (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='掌握度';

-- 15. 掌握度历史快照表
CREATE TABLE IF NOT EXISTS mastery_snapshot (
  id             BIGINT PRIMARY KEY AUTO_INCREMENT,
  user_id        BIGINT NOT NULL,
  task_id        BIGINT NOT NULL,
  kp_code        VARCHAR(32) NOT NULL,
  exam_score     DECIMAL(4,3) NOT NULL,
  mastery_before DECIMAL(4,3),
  mastery_after  DECIMAL(4,3) NOT NULL,
  created_at     DATETIME DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_user_kp_time (user_id, kp_code, created_at),
  INDEX idx_user_task (user_id, task_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='掌握度快照';

-- 16. FSRS 复习条目表
CREATE TABLE IF NOT EXISTS review_item (
  id          BIGINT PRIMARY KEY AUTO_INCREMENT,
  user_id     BIGINT NOT NULL,
  question_id BIGINT NOT NULL,
  state       VARCHAR(20) DEFAULT 'NEW',
  stability   DECIMAL(8,3) DEFAULT 0,
  difficulty  DECIMAL(6,3) DEFAULT 0,
  due_at      DATETIME NOT NULL,
  last_review DATETIME,
  last_rating TINYINT,
  reps        INT DEFAULT 0,
  lapses      INT DEFAULT 0,
  UNIQUE KEY uk_user_q (user_id, question_id),
  INDEX idx_user_due (user_id, due_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='FSRS 复习条目';

-- 17. 死信表
CREATE TABLE IF NOT EXISTS task_dead_letter (
  id          BIGINT PRIMARY KEY AUTO_INCREMENT,
  task_id     BIGINT NOT NULL,
  trace_id    VARCHAR(64),
  stage       VARCHAR(20),
  error_stack TEXT,
  payload     JSON,
  retry_count INT DEFAULT 0,
  resolved    TINYINT DEFAULT 0,
  created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_task (task_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='死信';

-- 18. 用户 Obsidian 复盘笔记表（反向回流与增量同步）
CREATE TABLE IF NOT EXISTS user_study_note (
  id          BIGINT PRIMARY KEY AUTO_INCREMENT,
  user_id     BIGINT NOT NULL,
  note_key    VARCHAR(255) NOT NULL,
  kp_code     VARCHAR(32),
  question_id BIGINT,
  title       VARCHAR(255),
  content     TEXT,
  source      VARCHAR(32) DEFAULT 'obsidian',
  created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
  updated_at  DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uk_user_note (user_id, note_key),
  INDEX idx_user_kp (user_id, kp_code),
  INDEX idx_user_question (user_id, question_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='用户复盘笔记';

-- 19. 苏格拉底多轮对话消息表
CREATE TABLE IF NOT EXISTS socratic_message (
  id              BIGINT PRIMARY KEY AUTO_INCREMENT,
  user_id         BIGINT NOT NULL,
  question_id     BIGINT NOT NULL,
  role            VARCHAR(16) NOT NULL,
  step            INT DEFAULT 1,
  content         TEXT,
  question_prompt TEXT,
  citations_json  TEXT,
  spoiler_free    TINYINT DEFAULT 1,
  model           VARCHAR(64),
  created_at      DATETIME DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_user_question (user_id, question_id, id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='苏格拉底对话消息';

-- 20. 7 日学习计划打卡表
CREATE TABLE IF NOT EXISTS study_plan_checkin (
  id          BIGINT PRIMARY KEY AUTO_INCREMENT,
  user_id     BIGINT NOT NULL,
  subject     VARCHAR(32) NOT NULL,
  plan_day    INT NOT NULL,
  checked     TINYINT DEFAULT 0,
  note        VARCHAR(500),
  updated_at  DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  UNIQUE KEY uk_user_subject_day (user_id, subject, plan_day)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='7 日计划打卡';

-- 21. AI 学科对话会话表
CREATE TABLE IF NOT EXISTS chat_thread (
  id          BIGINT PRIMARY KEY AUTO_INCREMENT,
  user_id     BIGINT NOT NULL,
  title       VARCHAR(120) NOT NULL DEFAULT '新对话',
  mode        VARCHAR(16) NOT NULL DEFAULT 'socratic',
  created_at  DATETIME DEFAULT CURRENT_TIMESTAMP,
  updated_at  DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_user_updated (user_id, updated_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='AI 学科对话会话';

-- 22. AI 学科对话消息表
CREATE TABLE IF NOT EXISTS chat_message (
  id             BIGINT PRIMARY KEY AUTO_INCREMENT,
  user_id        BIGINT NOT NULL,
  thread_id      BIGINT NOT NULL,
  role           VARCHAR(16) NOT NULL,
  content        TEXT NOT NULL,
  mode           VARCHAR(16),
  model          VARCHAR(64),
  citations_json TEXT,
  grounded       TINYINT DEFAULT 0,
  created_at     DATETIME DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_thread (thread_id, id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COMMENT='AI 学科对话消息';

-- 初始学科配置：与 data/knowledge/subjects/registry.json 的 7 个示范学科包保持一致
INSERT INTO subject_config
(subject_code, subject_name, stage, category, kp_count, chunk_count, edge_count,
 has_math_formula, description, source_license, index_path, prompt_version, question_regex, enabled)
VALUES
('analog_circuit','模拟电子技术','university','University',45,289,51,1,'模拟电子技术 · 全量知识包（45 知识点 / 289 卡片）','自建原创（依据公开教学大纲整理，未摘录教材原文）','/app/data/knowledge/subjects/analog_circuit/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('biology_high','高中生物','high','K12',135,1218,222,0,'高中生物 · 全量知识包（135 知识点 / 1218 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/biology_high/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('biology_junior','初中生物','junior','K12',66,595,89,0,'初中生物 · 全量知识包（66 知识点 / 595 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/biology_junior/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('chemistry_high','高中化学','high','K12',102,966,180,1,'高中化学 · 全量知识包（102 知识点 / 966 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/chemistry_high/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('chemistry_junior','初中化学','junior','K12',45,408,80,1,'初中化学 · 全量知识包（45 知识点 / 408 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/chemistry_junior/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('chinese_high','高中语文','high','K12',144,1296,183,0,'高中语文 · 全量知识包（144 知识点 / 1296 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/chinese_high/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('chinese_junior','初中语文','junior','K12',189,1701,224,0,'初中语文 · 全量知识包（189 知识点 / 1701 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/chinese_junior/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('chinese_primary','小学语文','primary','K12',494,4446,656,0,'小学语文 · 全量知识包（494 知识点 / 4446 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/chinese_primary/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('college_math','高等数学','university','University',33,225,36,1,'高等数学 · 全量知识包（33 知识点 / 225 卡片）','自建原创（依据公开教学大纲整理，未摘录教材原文）','/app/data/knowledge/subjects/college_math/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('college_physics','大学物理','university','University',45,310,38,1,'大学物理 · 全量知识包（45 知识点 / 310 卡片）','自建原创（依据公开教学大纲整理，未摘录教材原文）','/app/data/knowledge/subjects/college_physics/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('cs_408','计算机专业基础 408','university','University',96,576,114,1,'计算机专业基础 408 · 全量知识包（96 知识点 / 576 卡片）','Apache-2.0（自建原创）','/app/data/knowledge/subjects/cs_408/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('database_systems','数据库系统原理','university','University',17,102,17,1,'数据库系统原理 · 全量知识包（17 知识点 / 102 卡片）','自建原创（依据公开教学大纲整理，未摘录教材原文）','/app/data/knowledge/subjects/database_systems/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('digital_circuit','数字电子技术','university','University',45,283,62,1,'数字电子技术 · 全量知识包（45 知识点 / 283 卡片）','自建原创（依据公开教学大纲整理，未摘录教材原文）','/app/data/knowledge/subjects/digital_circuit/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('discrete_math','离散数学','university','University',27,175,30,1,'离散数学 · 全量知识包（27 知识点 / 175 卡片）','自建原创（依据公开教学大纲整理，未摘录教材原文）','/app/data/knowledge/subjects/discrete_math/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('english_high','高中英语','high','K12',259,2331,277,0,'高中英语 · 全量知识包（259 知识点 / 2331 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/english_high/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('english_junior','初中英语','junior','K12',257,2313,332,0,'初中英语 · 全量知识包（257 知识点 / 2313 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/english_junior/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('english_primary','小学英语','primary','K12',275,2475,368,0,'小学英语 · 全量知识包（275 知识点 / 2475 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/english_primary/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('geography_high','高中地理','high','K12',119,1071,190,0,'高中地理 · 全量知识包（119 知识点 / 1071 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/geography_high/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('geography_junior','初中地理','junior','K12',59,531,76,0,'初中地理 · 全量知识包（59 知识点 / 531 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/geography_junior/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('history_high','高中历史','high','K12',120,1080,204,0,'高中历史 · 全量知识包（120 知识点 / 1080 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/history_high/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('history_junior','初中历史','junior','K12',134,1206,213,0,'初中历史 · 全量知识包（134 知识点 / 1206 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/history_junior/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('linear_algebra','线性代数','university','University',23,157,29,1,'线性代数 · 全量知识包（23 知识点 / 157 卡片）','自建原创（依据公开教学大纲整理，未摘录教材原文）','/app/data/knowledge/subjects/linear_algebra/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('math_high','高中数学','high','K12',271,2439,389,1,'高中数学 · 全量知识包（271 知识点 / 2439 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/math_high/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('math_junior','初中数学','junior','K12',315,2897,563,1,'初中数学 · 全量知识包（315 知识点 / 2897 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/math_junior/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('math_primary','小学数学','primary','K12',294,2708,478,1,'小学数学 · 全量知识包（294 知识点 / 2708 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/math_primary/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('morality_junior','初中道德与法治','junior','K12',110,990,101,0,'初中道德与法治 · 全量知识包（110 知识点 / 990 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/morality_junior/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('morality_primary','小学道德与法治','primary','K12',159,1431,227,0,'小学道德与法治 · 全量知识包（159 知识点 / 1431 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/morality_primary/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('physics_high','高中物理','high','K12',177,1651,409,1,'高中物理 · 全量知识包（177 知识点 / 1651 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/physics_high/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('physics_junior','初中物理','junior','K12',92,890,123,1,'初中物理 · 全量知识包（92 知识点 / 890 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/physics_junior/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('politics_high','高中思想政治','high','K12',153,1377,242,0,'高中思想政治 · 全量知识包（153 知识点 / 1377 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/politics_high/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('probability_stats','概率论与数理统计','university','University',32,220,39,1,'概率论与数理统计 · 全量知识包（32 知识点 / 220 卡片）','自建原创（依据公开教学大纲整理，未摘录教材原文）','/app/data/knowledge/subjects/probability_stats/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('programming','程序设计基础（C 语言）','university','University',38,230,46,0,'程序设计基础（C 语言） · 全量知识包（38 知识点 / 230 卡片）','自建原创（依据公开教学大纲整理，未摘录教材原文）','/app/data/knowledge/subjects/programming/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('science_primary','小学科学','primary','K12',262,2358,329,0,'小学科学 · 全量知识包（262 知识点 / 2358 卡片）','CC BY-NC 4.0（cn-math-taxonomy）','/app/data/knowledge/subjects/science_primary/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1),
('software_engineering','软件工程','university','University',17,103,17,0,'软件工程 · 全量知识包（17 知识点 / 103 卡片）','自建原创（依据公开教学大纲整理，未摘录教材原文）','/app/data/knowledge/subjects/software_engineering/index/faiss.index','v1','^[0-9]{1,2}[.、．]',1)
ON DUPLICATE KEY UPDATE
 subject_name = VALUES(subject_name), stage = VALUES(stage), category = VALUES(category),
 kp_count = VALUES(kp_count), chunk_count = VALUES(chunk_count), edge_count = VALUES(edge_count),
 has_math_formula = VALUES(has_math_formula), description = VALUES(description),
 source_license = VALUES(source_license), index_path = VALUES(index_path),
 prompt_version = VALUES(prompt_version), question_regex = VALUES(question_regex),
 enabled = VALUES(enabled);

-- ===== 二级索引（幂等） =====
-- 老库上直接重跑本脚本会因为 Duplicate key name 报错；改用存储过程按 information_schema 判断后再建。
-- 2026-12-16 新增列同样需要补齐，迁移入口见 deploy/migrate.sql。
DELIMITER $$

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
  END IF;
END$$

DELIMITER ;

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

DROP PROCEDURE IF EXISTS zhiyue_ensure_index;
