-- Migration 004: Social Activity Monitor Daily Snapshots (Zalo OA, Facebook Fanpage, TikTok)
-- Idempotent creation of account-level and post-level daily metric snapshot tables.

CREATE TABLE IF NOT EXISTS `table_social_account_daily_metrics` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `account_id` INT UNSIGNED NOT NULL,
  `platform` VARCHAR(32) NOT NULL,
  `snapshot_date` DATE NOT NULL,
  `followers_count` INT UNSIGNED NOT NULL DEFAULT 0,
  `likes_or_fans_count` INT UNSIGNED NOT NULL DEFAULT 0,
  `talking_about_count` INT UNSIGNED NOT NULL DEFAULT 0,
  `posts_fetched_count` INT UNSIGNED NOT NULL DEFAULT 0,
  `cumulative_views` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `cumulative_reactions` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `cumulative_comments` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `cumulative_shares` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `reactions_breakdown_json` TEXT NULL DEFAULT NULL,
  `updated_at` DATETIME NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_social_acc_daily` (`account_id`, `snapshot_date`),
  KEY `idx_social_acc_plat_day` (`platform`, `snapshot_date`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `table_social_post_daily_metrics` (
  `id` BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
  `account_id` INT UNSIGNED NOT NULL,
  `platform` VARCHAR(32) NOT NULL,
  `external_post_id` VARCHAR(191) NOT NULL,
  `snapshot_date` DATE NOT NULL,
  `post_created_at` DATETIME NULL DEFAULT NULL,
  `post_type` VARCHAR(32) NOT NULL DEFAULT 'post',
  `title` VARCHAR(300) NULL DEFAULT NULL,
  `thumb_url` VARCHAR(600) NULL DEFAULT NULL,
  `external_url` VARCHAR(600) NULL DEFAULT NULL,
  `views_count` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `reactions_count` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `comments_count` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `shares_count` BIGINT UNSIGNED NOT NULL DEFAULT 0,
  `rx_like` INT UNSIGNED NOT NULL DEFAULT 0,
  `rx_love` INT UNSIGNED NOT NULL DEFAULT 0,
  `rx_haha` INT UNSIGNED NOT NULL DEFAULT 0,
  `rx_wow` INT UNSIGNED NOT NULL DEFAULT 0,
  `rx_sad` INT UNSIGNED NOT NULL DEFAULT 0,
  `rx_angry` INT UNSIGNED NOT NULL DEFAULT 0,
  `updated_at` DATETIME NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_social_post_daily` (`account_id`, `external_post_id`, `snapshot_date`),
  KEY `idx_social_post_day` (`snapshot_date`),
  KEY `idx_social_post_created` (`post_created_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
