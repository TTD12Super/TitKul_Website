-- Migration 005: Multi-site publishing for news / case study.
-- `sites` is a comma-separated list of site codes the record is published to:
--   main     = website chính TITKUL
--   mamnon   = website Mầm non
--   phothong = website Phổ thông (cấp 1-2-3)
-- Existing rows default to the main website only, so nothing changes on titkul.vn.
-- Idempotent: safe to run more than once (MariaDB 10.0.2+ supports IF NOT EXISTS).

ALTER TABLE `table_news`
  ADD COLUMN IF NOT EXISTS `sites` VARCHAR(64) NOT NULL DEFAULT 'main';

UPDATE `table_news` SET `sites` = 'main' WHERE `sites` IS NULL OR TRIM(`sites`) = '';

-- Rollback (only if no record has been published to the new sites yet):
--   ALTER TABLE `table_news` DROP COLUMN `sites`;
