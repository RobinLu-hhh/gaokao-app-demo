-- ============================================================
-- 高考志愿填报 · 数据库初始化
-- MySQL 8.0 docker-entrypoint-initdb.d 自动执行
-- ============================================================

-- 使用数据库
USE gaokao_zhiyuan;

-- ---- 省份元数据 ----
CREATE TABLE IF NOT EXISTS provinces (
    code VARCHAR(4) NOT NULL COMMENT '省份行政编码',
    name VARCHAR(32) NOT NULL,
    subject_mode VARCHAR(32) NOT NULL COMMENT '选科模式',
    admission_mode VARCHAR(32) NOT NULL COMMENT '投档模式',
    batch_count SMALLINT NOT NULL,
    hot BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (code),
    INDEX idx_hot (hot)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---- 专业主档 ----
CREATE TABLE IF NOT EXISTS majors (
    code VARCHAR(32) NOT NULL COMMENT 'cs/med/law/econ …',
    name VARCHAR(64) NOT NULL,
    category VARCHAR(16) NOT NULL COMMENT '工/理/医/文/经/管/法/教/农/艺',
    first_level_discipline VARCHAR(64) NOT NULL COMMENT '"计算机类" / "临床医学类"',
    hot_score SMALLINT NOT NULL DEFAULT 50 COMMENT '热度 0-100',
    default_subject_requirement VARCHAR(32) NOT NULL DEFAULT '不限',
    score_offset SMALLINT NOT NULL DEFAULT 0,
    PRIMARY KEY (code),
    UNIQUE INDEX idx_name (name),
    INDEX idx_category (category)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---- 一分一段表 ----
CREATE TABLE IF NOT EXISTS rank_lookup (
    id INT NOT NULL AUTO_INCREMENT,
    province_code VARCHAR(4) NOT NULL,
    year SMALLINT NOT NULL,
    primary_subject VARCHAR(8) NOT NULL COMMENT '物理/历史',
    score SMALLINT NOT NULL,
    cumulative_rank INT NOT NULL COMMENT '累计位次',
    PRIMARY KEY (id),
    UNIQUE KEY uk_rank_score (province_code, year, primary_subject, score),
    INDEX idx_rank_lookup (province_code, year, primary_subject)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---- 院校专业录取记录 ----
CREATE TABLE IF NOT EXISTS admission_records (
    id VARCHAR(64) NOT NULL,
    target_province_code VARCHAR(4) NOT NULL COMMENT '面向哪个省份的考生',
    year SMALLINT NOT NULL DEFAULT 2025,
    school_name VARCHAR(64) NOT NULL,
    school_level VARCHAR(16) NOT NULL COMMENT '985/211/双一流/公办/民办',
    major_name VARCHAR(64) NOT NULL,
    city VARCHAR(32) NOT NULL,
    province VARCHAR(32) NOT NULL COMMENT '院校所在省',
    tier VARCHAR(16) NOT NULL COMMENT 'reach/match/safety/floor',
    estimated_rank_top INT NOT NULL,
    estimated_rank_bottom INT NOT NULL,
    reference_score SMALLINT NOT NULL,
    admission_probability FLOAT NOT NULL,
    confidence VARCHAR(8) NOT NULL COMMENT 'green/yellow/orange/red',
    reason VARCHAR(500) NOT NULL DEFAULT '',
    subject_match BOOLEAN NOT NULL DEFAULT TRUE,
    display_order SMALLINT NOT NULL DEFAULT 0,
    PRIMARY KEY (id),
    INDEX idx_admission_query (target_province_code, year, tier)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---- 用户表 ----
CREATE TABLE IF NOT EXISTS users (
    id INT NOT NULL AUTO_INCREMENT,
    email VARCHAR(128) NOT NULL,
    password_hash VARCHAR(128) NOT NULL DEFAULT '' COMMENT 'bcrypt hash',
    nickname VARCHAR(64) NOT NULL DEFAULT '',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_login_at DATETIME NULL,
    PRIMARY KEY (id),
    UNIQUE INDEX idx_email (email)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---- 邮箱验证码 ----
CREATE TABLE IF NOT EXISTS verification_codes (
    id INT NOT NULL AUTO_INCREMENT,
    email VARCHAR(128) NOT NULL,
    code VARCHAR(8) NOT NULL COMMENT '6 位数字',
    purpose VARCHAR(16) NOT NULL DEFAULT 'login' COMMENT 'login/register/reset_password',
    used BOOLEAN NOT NULL DEFAULT FALSE,
    expires_at DATETIME NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (id),
    INDEX idx_code_email_purpose (email, purpose, used)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ---- 用户表单快照 ----
CREATE TABLE IF NOT EXISTS user_form_profiles (
    user_id INT NOT NULL,
    province VARCHAR(32) NOT NULL DEFAULT '',
    province_code VARCHAR(4) NOT NULL DEFAULT '',
    score SMALLINT NULL,
    `rank` INT NULL,
    rank_confidence VARCHAR(8) NOT NULL DEFAULT '',
    rank_source VARCHAR(16) NOT NULL DEFAULT '',
    primary_subject VARCHAR(8) NOT NULL DEFAULT '',
    secondary_subjects JSON NOT NULL,
    school_types JSON NOT NULL,
    regions JSON NOT NULL,
    excluded_regions JSON NOT NULL,
    majors JSON NOT NULL,
    excluded_majors JSON NOT NULL,
    weights JSON NOT NULL,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
