-- ============================================================================
-- Migration 003: Sota Social Studio F3 — Reverse Sync Metadata & Optimistic Versioning
-- Engine/Charset: InnoDB / utf8mb4_unicode_ci (matching 002_social_publishing.sql)
-- Idempotent on MariaDB 10.11+ (`ADD COLUMN IF NOT EXISTS`).
--
-- Pre-run check:
--   SHOW COLUMNS FROM `table_social_post_targets`;
--
-- Rollback guide (non-destructive to core post/target rows):
--   ALTER TABLE `table_social_post_targets`
--     DROP COLUMN IF EXISTS `last_sync_summary_json`,
--     DROP COLUMN IF EXISTS `remote_deleted_at`,
--     DROP COLUMN IF EXISTS `last_synced_at`,
--     DROP COLUMN IF EXISTS `target_version`;
-- ============================================================================

ALTER TABLE `table_social_post_targets`
    ADD COLUMN IF NOT EXISTS `target_version` INT UNSIGNED NOT NULL DEFAULT 1 AFTER `updated_at`,
    ADD COLUMN IF NOT EXISTS `last_synced_at` DATETIME NULL AFTER `target_version`,
    ADD COLUMN IF NOT EXISTS `remote_deleted_at` DATETIME NULL AFTER `last_synced_at`,
    ADD COLUMN IF NOT EXISTS `last_sync_summary_json` TEXT NULL AFTER `remote_deleted_at`;
