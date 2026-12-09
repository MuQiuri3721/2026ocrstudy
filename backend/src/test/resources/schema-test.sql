CREATE TABLE IF NOT EXISTS sys_user (
  id         BIGINT AUTO_INCREMENT PRIMARY KEY,
  username   VARCHAR(50) NOT NULL UNIQUE,
  password   VARCHAR(100) NOT NULL,
  email      VARCHAR(100) NOT NULL UNIQUE,
  nickname   VARCHAR(50),
  status     INT DEFAULT 1,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS file_record (
  id            BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id       BIGINT NOT NULL,
  original_name VARCHAR(255),
  storage_path  VARCHAR(500),
  ext           VARCHAR(20),
  mime          VARCHAR(100),
  size          BIGINT,
  page_count    INT,
  sha256        VARCHAR(64),
  created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS knowledge_point (
  id               BIGINT AUTO_INCREMENT PRIMARY KEY,
  code             VARCHAR(32),
  subject          VARCHAR(32),
  stage            VARCHAR(20),
  name             VARCHAR(200),
  chapter          VARCHAR(200),
  exam_weight      DECIMAL(3,2) DEFAULT 1.00,
  mastery_standard VARCHAR(2000),
  curriculum_ref   VARCHAR(200),
  parent_code      VARCHAR(32)
);

CREATE TABLE IF NOT EXISTS parse_task (
  id               BIGINT AUTO_INCREMENT PRIMARY KEY,
  task_no          VARCHAR(32),
  trace_id         VARCHAR(64),
  user_id          BIGINT NOT NULL,
  file_id          BIGINT,
  subject          VARCHAR(32),
  page_range       VARCHAR(32),
  status           VARCHAR(20),
  stage            VARCHAR(20),
  progress         INT DEFAULT 0,
  retry_count      INT DEFAULT 0,
  idempotent_key   VARCHAR(64),
  pipeline_version VARCHAR(20),
  error_msg        VARCHAR(500),
  deleted          INT DEFAULT 0,
  created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  updated_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  finished_at      TIMESTAMP
);

CREATE TABLE IF NOT EXISTS doc_page (
  id                   BIGINT AUTO_INCREMENT PRIMARY KEY,
  user_id              BIGINT NOT NULL,
  task_id              BIGINT NOT NULL,
  page_no              INT,
  raw_image_path       VARCHAR(500),
  processed_image_path VARCHAR(500),
  layout_type          VARCHAR(20),
  raw_width            INT,
  raw_height           INT,
  processed_width      INT,
  processed_height     INT,
  avg_confidence       DECIMAL(4,3)
);

CREATE TABLE IF NOT EXISTS task_dead_letter (
  id          BIGINT AUTO_INCREMENT PRIMARY KEY,
  task_id     BIGINT NOT NULL,
  trace_id    VARCHAR(64),
  stage       VARCHAR(20),
  error_stack VARCHAR(2000),
  payload     VARCHAR(2000),
  retry_count INT DEFAULT 0,
  resolved    INT DEFAULT 0,
  created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
