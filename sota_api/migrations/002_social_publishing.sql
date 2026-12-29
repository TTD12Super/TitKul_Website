-- Migration: 002_social_publishing.sql
-- Purpose: Social Publishing Backend schema (accounts, posts, targets, jobs, OAuth states, share packages, audit logs).
--
-- IMPORTANT BEFORE RUNNING:
-- 1. Backup your MySQL database first:
--      mysqldump --single-transaction --routines --triggers -u <DB_USER> -p <DB_NAME> > backup_before_002_social.sql
-- 2. Verify DB_PREFIX in sota_api/.env (default is `table_`).
--    If your environment uses a custom DB_PREFIX (for example `sota_`), replace `` `table_social_ ``
--    with `` `<DB_PREFIX>social_ `` before applying this script.
-- 3. All DATETIME columns store UTC timestamps without timezone offset.
-- 4. This script is idempotent (`CREATE TABLE IF NOT EXISTS`) and does not modify existing Sota tables.

CREATE TABLE IF NOT EXISTS `table_social_accounts` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `platform` VARCHAR(32) NOT NULL COMMENT 'zalo_oa | facebook_page | tiktok',
    `external_account_id` VARCHAR(191) NOT NULL,
    `display_name` VARCHAR(255) NOT NULL DEFAULT '',
    `status` VARCHAR(40) NOT NULL DEFAULT 'connected' COMMENT 'connected | reauthorization_required | disconnected | error',
    `granted_scopes` TEXT NULL,
    `access_token_ciphertext` TEXT NULL,
    `refresh_token_ciphertext` TEXT NULL,
    `access_token_expires_at` DATETIME NULL,
    `refresh_token_expires_at` DATETIME NULL,
    `token_key_version` SMALLINT UNSIGNED NOT NULL DEFAULT 1,
    `capabilities_json` TEXT NULL,
    `connected_by_admin_id` BIGINT NOT NULL,
    `created_at` DATETIME NOT NULL,
    `updated_at` DATETIME NOT NULL,
    `last_checked_at` DATETIME NULL,
    `last_error_code` VARCHAR(80) NULL,
    `is_active` TINYINT(1) NOT NULL DEFAULT 1,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_social_platform_ext` (`platform`, `external_account_id`),
    INDEX `idx_social_accounts_status` (`platform`, `status`, `is_active`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `table_social_posts` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `title` VARCHAR(300) NULL,
    `body_text` MEDIUMTEXT NOT NULL,
    `media_json` MEDIUMTEXT NULL,
    `created_by_admin_id` BIGINT NOT NULL,
    `updated_by_admin_id` BIGINT NOT NULL,
    `state` VARCHAR(32) NOT NULL DEFAULT 'draft' COMMENT 'draft | ready | scheduled | publishing | published | partial | failed | cancelled',
    `scheduled_at` DATETIME NULL COMMENT 'Stored in UTC',
    `scheduled_timezone` VARCHAR(64) NULL,
    `created_at` DATETIME NOT NULL,
    `updated_at` DATETIME NOT NULL,
    `deleted_at` DATETIME NULL,
    PRIMARY KEY (`id`),
    INDEX `idx_social_posts_state_created` (`deleted_at`, `state`, `created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `table_social_post_targets` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `post_id` BIGINT UNSIGNED NOT NULL,
    `platform` VARCHAR(32) NOT NULL COMMENT 'zalo_personal | zalo_oa | facebook_page | tiktok',
    `social_account_id` BIGINT UNSIGNED NOT NULL DEFAULT 0 COMMENT '0 ONLY for zalo_personal; real table_social_accounts.id for OAuth platforms',
    `platform_payload_json` MEDIUMTEXT NULL,
    `state` VARCHAR(40) NOT NULL DEFAULT 'draft' COMMENT 'draft | queued | publishing | published | queued_in_inbox | failed | delete_queued | deleted | manual_share_required | manually_shared | unsupported',
    `external_post_id` VARCHAR(191) NULL,
    `external_url` VARCHAR(1000) NULL,
    `provider_publish_id` VARCHAR(191) NULL,
    `published_at` DATETIME NULL,
    `manually_shared_at` DATETIME NULL,
    `manually_shared_by` VARCHAR(191) NULL,
    `last_attempt_at` DATETIME NULL,
    `attempt_count` INT UNSIGNED NOT NULL DEFAULT 0,
    `last_error_code` VARCHAR(80) NULL,
    `last_error_message` VARCHAR(500) NULL,
    `created_at` DATETIME NOT NULL,
    `updated_at` DATETIME NOT NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_social_post_target` (`post_id`, `platform`, `social_account_id`),
    INDEX `idx_social_targets_state` (`platform`, `state`, `published_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `table_social_jobs` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `target_id` BIGINT UNSIGNED NULL,
    `account_id` BIGINT UNSIGNED NULL,
    `job_type` VARCHAR(40) NOT NULL COMMENT 'publish | poll_status | delete | edit | refresh_account',
    `state` VARCHAR(32) NOT NULL DEFAULT 'queued' COMMENT 'queued | running | succeeded | failed | cancelled | dead_letter',
    `available_at` DATETIME NOT NULL,
    `attempt_count` INT UNSIGNED NOT NULL DEFAULT 0,
    `max_attempts` INT UNSIGNED NOT NULL DEFAULT 4,
    `lease_until` DATETIME NULL,
    `locked_by` VARCHAR(128) NULL,
    `idempotency_key` VARCHAR(191) NOT NULL,
    `payload_json` TEXT NULL,
    `result_json` TEXT NULL,
    `last_error_code` VARCHAR(80) NULL,
    `last_error_message` VARCHAR(500) NULL,
    `created_at` DATETIME NOT NULL,
    `updated_at` DATETIME NOT NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_social_jobs_idem` (`idempotency_key`),
    INDEX `idx_social_jobs_claim` (`state`, `available_at`, `lease_until`),
    INDEX `idx_social_jobs_target` (`target_id`, `state`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `table_social_oauth_states` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `state_hash` CHAR(64) NOT NULL,
    `platform` VARCHAR(32) NOT NULL,
    `admin_id` BIGINT NOT NULL,
    `code_verifier_ciphertext` TEXT NULL,
    `redirect_after` VARCHAR(500) NULL,
    `expires_at` DATETIME NOT NULL,
    `consumed_at` DATETIME NULL,
    `created_at` DATETIME NOT NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_social_oauth_state_hash` (`state_hash`),
    INDEX `idx_social_oauth_expires` (`expires_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `table_social_share_packages` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `target_id` BIGINT UNSIGNED NOT NULL,
    `post_id` BIGINT UNSIGNED NOT NULL,
    `token_hash` CHAR(64) NOT NULL,
    `created_by_admin_id` BIGINT NOT NULL,
    `allow_mobile_confirm` TINYINT(1) NOT NULL DEFAULT 1,
    `expires_at` DATETIME NOT NULL,
    `revoked_at` DATETIME NULL,
    `open_count` INT UNSIGNED NOT NULL DEFAULT 0,
    `last_opened_at` DATETIME NULL,
    `confirmations_json` MEDIUMTEXT NULL,
    `created_at` DATETIME NOT NULL,
    PRIMARY KEY (`id`),
    UNIQUE KEY `uq_social_share_token_hash` (`token_hash`),
    INDEX `idx_social_share_target` (`target_id`, `revoked_at`, `expires_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `table_social_audit_logs` (
    `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
    `actor_admin_id` BIGINT NULL,
    `actor_label` VARCHAR(191) NULL,
    `action` VARCHAR(64) NOT NULL,
    `object_type` VARCHAR(40) NOT NULL,
    `object_id` BIGINT UNSIGNED NOT NULL DEFAULT 0,
    `platform` VARCHAR(32) NULL,
    `result_code` VARCHAR(64) NOT NULL,
    `details_json` TEXT NULL,
    `created_at` DATETIME NOT NULL,
    PRIMARY KEY (`id`),
    INDEX `idx_social_audit_created` (`created_at`),
    INDEX `idx_social_audit_object` (`object_type`, `object_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================================================
-- MANUAL ROLLBACK INSTRUCTIONS (DO NOT UNCOMMENT UNLESS INTENTIONALLY DROPPING
-- ALL SOCIAL PUBLISHING DATA AFTER TAKING A FULL BACKUP):
--
-- DROP TABLE IF EXISTS `table_social_audit_logs`;
-- DROP TABLE IF EXISTS `table_social_share_packages`;
-- DROP TABLE IF EXISTS `table_social_oauth_states`;
-- DROP TABLE IF EXISTS `table_social_jobs`;
-- DROP TABLE IF EXISTS `table_social_post_targets`;
-- DROP TABLE IF EXISTS `table_social_posts`;
-- DROP TABLE IF EXISTS `table_social_accounts`;
-- ============================================================================
