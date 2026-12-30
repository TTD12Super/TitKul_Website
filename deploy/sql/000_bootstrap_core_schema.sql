-- =============================================================================
-- Core base schema bootstrap (`CREATE TABLE IF NOT EXISTS`) for fresh MariaDB
-- instances (CI runners and first-time Docker deployments prior to SQL dump import).
-- Safe to run on an existing database because every statement uses IF NOT EXISTS.
-- =============================================================================

SET NAMES utf8mb4;

CREATE TABLE IF NOT EXISTS `table_user` (
  `id` int(10) unsigned NOT NULL AUTO_INCREMENT,
  `username` varchar(120) NOT NULL DEFAULT '',
  `password` varchar(255) NOT NULL DEFAULT '',
  `password_hash_v2` varchar(255) DEFAULT NULL,
  `ten` varchar(255) DEFAULT '',
  `email` varchar(255) DEFAULT '',
  `dienthoai` varchar(50) DEFAULT '',
  `role` tinyint(4) NOT NULL DEFAULT 3,
  `quyen` text DEFAULT NULL,
  `login_session` varchar(255) DEFAULT '',
  `user_token` varchar(255) DEFAULT '',
  `lastlogin` varchar(50) DEFAULT '',
  `hienthi` tinyint(1) NOT NULL DEFAULT 1,
  `stt` int(11) NOT NULL DEFAULT 1,
  PRIMARY KEY (`id`),
  KEY `idx_username` (`username`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `table_user_limit` (
  `id` int(10) unsigned NOT NULL AUTO_INCREMENT,
  `login_ip` varchar(64) NOT NULL DEFAULT '',
  `login_attempts` int(11) NOT NULL DEFAULT 0,
  `attempt_time` int(11) NOT NULL DEFAULT 0,
  `locked_time` int(11) NOT NULL DEFAULT 0,
  PRIMARY KEY (`id`),
  KEY `idx_login_ip` (`login_ip`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `table_user_log` (
  `id` int(10) unsigned NOT NULL AUTO_INCREMENT,
  `id_user` int(11) NOT NULL DEFAULT 0,
  `ip` varchar(64) DEFAULT '',
  `timelog` int(11) NOT NULL DEFAULT 0,
  `user_agent` varchar(500) DEFAULT '',
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `table_news` (
  `id` int(10) unsigned NOT NULL AUTO_INCREMENT,
  `id_list` int(11) DEFAULT 0,
  `id_cat` int(11) DEFAULT 0,
  `id_item` int(11) DEFAULT 0,
  `id_sub` int(11) DEFAULT 0,
  `photo` varchar(255) DEFAULT NULL,
  `icon` varchar(255) DEFAULT NULL,
  `options` text DEFAULT NULL,
  `tenkhongdauvi` varchar(255) DEFAULT '',
  `tenkhongdauen` varchar(255) DEFAULT '',
  `noidungvi` mediumtext DEFAULT NULL,
  `noidungen` mediumtext DEFAULT NULL,
  `motanganvi` text DEFAULT NULL,
  `motanganen` text DEFAULT NULL,
  `motavi` text DEFAULT NULL,
  `motaen` text DEFAULT NULL,
  `tenvi` varchar(255) DEFAULT '',
  `tenen` varchar(255) DEFAULT '',
  `taptin` varchar(255) DEFAULT NULL,
  `link` varchar(500) DEFAULT NULL,
  `link_video` text DEFAULT NULL,
  `video` varchar(500) DEFAULT NULL,
  `diachi` varchar(255) DEFAULT NULL,
  `nghenghiep` varchar(255) DEFAULT NULL,
  `luotxem` int(11) DEFAULT 0,
  `stt` int(11) DEFAULT 1,
  `hienthi` tinyint(1) DEFAULT 1,
  `noibat` tinyint(1) DEFAULT 0,
  `type` varchar(40) DEFAULT '',
  `ngaytao` int(11) DEFAULT 0,
  `ngaysua` int(11) DEFAULT 0,
  `old_id` int(11) DEFAULT 0,
  `sites` varchar(64) NOT NULL DEFAULT 'main',
  PRIMARY KEY (`id`),
  KEY `idx_news_type_hienthi` (`type`, `hienthi`),
  KEY `idx_news_slug_vi` (`tenkhongdauvi`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `table_product` (
  `id` int(10) unsigned NOT NULL AUTO_INCREMENT,
  `id_list` int(11) DEFAULT 0,
  `id_cat` int(11) DEFAULT 0,
  `id_item` int(11) DEFAULT 0,
  `id_sub` int(11) DEFAULT 0,
  `id_brand` int(11) DEFAULT 0,
  `photo` varchar(255) DEFAULT NULL,
  `icon` varchar(255) DEFAULT NULL,
  `options` text DEFAULT NULL,
  `tenkhongdauvi` varchar(255) DEFAULT '',
  `tenkhongdauen` varchar(255) DEFAULT '',
  `noidungvi` mediumtext DEFAULT NULL,
  `noidungen` mediumtext DEFAULT NULL,
  `motanganvi` text DEFAULT NULL,
  `motanganen` text DEFAULT NULL,
  `motavi` text DEFAULT NULL,
  `motaen` text DEFAULT NULL,
  `tenvi` varchar(255) DEFAULT '',
  `tenen` varchar(255) DEFAULT '',
  `masp` varchar(100) DEFAULT '',
  `gia` double DEFAULT 0,
  `giamoi` double DEFAULT 0,
  `giakm` double DEFAULT 0,
  `luotxem` int(11) DEFAULT 0,
  `stt` int(11) DEFAULT 1,
  `hienthi` tinyint(1) DEFAULT 1,
  `noibat` tinyint(1) DEFAULT 0,
  `type` varchar(40) DEFAULT 'san-pham',
  `ngaytao` int(11) DEFAULT 0,
  `ngaysua` int(11) DEFAULT 0,
  PRIMARY KEY (`id`),
  KEY `idx_product_type` (`type`, `hienthi`),
  KEY `idx_product_slug` (`tenkhongdauvi`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `table_gallery` (
  `id` int(10) unsigned NOT NULL AUTO_INCREMENT,
  `id_photo` int(11) DEFAULT 0,
  `photo` varchar(255) DEFAULT NULL,
  `hash` varchar(20) DEFAULT NULL,
  `tenen` varchar(255) DEFAULT NULL,
  `tenvi` varchar(255) DEFAULT NULL,
  `id_mau` int(11) DEFAULT 0,
  `taptin` varchar(255) DEFAULT NULL,
  `link_video` text DEFAULT NULL,
  `stt` int(11) DEFAULT 0,
  `type` varchar(30) DEFAULT NULL,
  `com` varchar(255) DEFAULT NULL,
  `kind` varchar(30) DEFAULT NULL,
  `val` varchar(30) DEFAULT NULL,
  `hienthi` tinyint(1) DEFAULT 0,
  `ngaytao` int(11) DEFAULT 0,
  `ngaysua` int(11) DEFAULT 0,
  PRIMARY KEY (`id`),
  KEY `idx_gallery_parent` (`id_photo`, `com`, `type`, `kind`),
  KEY `idx_gallery_hash` (`hash`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `table_seo` (
  `id` int(10) unsigned NOT NULL AUTO_INCREMENT,
  `idmuc` int(11) DEFAULT 0,
  `com` varchar(60) DEFAULT '',
  `act` varchar(60) DEFAULT '',
  `type` varchar(60) DEFAULT '',
  `titlevi` varchar(255) DEFAULT '',
  `keywordsvi` text DEFAULT NULL,
  `descriptionvi` text DEFAULT NULL,
  `titleen` varchar(255) DEFAULT '',
  `keywordsen` text DEFAULT NULL,
  `descriptionen` text DEFAULT NULL,
  PRIMARY KEY (`id`),
  KEY `idx_seo_target` (`idmuc`, `com`, `act`, `type`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `table_static` (
  `id` int(10) unsigned NOT NULL AUTO_INCREMENT,
  `type` varchar(50) DEFAULT '',
  `tenvi` varchar(255) DEFAULT '',
  `tenen` varchar(255) DEFAULT '',
  `motavi` text DEFAULT NULL,
  `motaen` text DEFAULT NULL,
  `noidungvi` mediumtext DEFAULT NULL,
  `noidungen` mediumtext DEFAULT NULL,
  `photo` varchar(255) DEFAULT NULL,
  `options` text DEFAULT NULL,
  `hienthi` tinyint(1) DEFAULT 1,
  `ngaytao` int(11) DEFAULT 0,
  `ngaysua` int(11) DEFAULT 0,
  PRIMARY KEY (`id`),
  KEY `idx_static_type` (`type`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `table_photo` (
  `id` int(10) unsigned NOT NULL AUTO_INCREMENT,
  `photo` varchar(255) DEFAULT NULL,
  `tenvi` varchar(255) DEFAULT '',
  `tenen` varchar(255) DEFAULT '',
  `motavi` text DEFAULT NULL,
  `motaen` text DEFAULT NULL,
  `link` varchar(500) DEFAULT '',
  `link_video` text DEFAULT NULL,
  `options` text DEFAULT NULL,
  `type` varchar(50) DEFAULT '',
  `act` varchar(50) DEFAULT 'photo_multi',
  `stt` int(11) DEFAULT 1,
  `hienthi` tinyint(1) DEFAULT 1,
  `ngaytao` int(11) DEFAULT 0,
  `ngaysua` int(11) DEFAULT 0,
  PRIMARY KEY (`id`),
  KEY `idx_photo_type_act` (`type`, `act`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `table_contact` (
  `id` int(10) unsigned NOT NULL AUTO_INCREMENT,
  `ten` varchar(255) DEFAULT '',
  `dienthoai` varchar(50) DEFAULT '',
  `diachi` varchar(255) DEFAULT '',
  `email` varchar(255) DEFAULT '',
  `tieude` varchar(255) DEFAULT '',
  `noidung` text DEFAULT NULL,
  `ghichu` text DEFAULT NULL,
  `taptin` varchar(255) DEFAULT NULL,
  `stt` int(11) DEFAULT 1,
  `hienthi` tinyint(1) DEFAULT 0,
  `ngaytao` int(11) DEFAULT 0,
  `ngaysua` int(11) DEFAULT 0,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `table_newsletter` (
  `id` int(10) unsigned NOT NULL AUTO_INCREMENT,
  `ten` varchar(255) DEFAULT '',
  `taptin` varchar(255) DEFAULT NULL,
  `email` varchar(255) DEFAULT '',
  `dienthoai` varchar(50) DEFAULT '',
  `chude` varchar(255) DEFAULT '',
  `noidung` text DEFAULT NULL,
  `ghichu` text DEFAULT NULL,
  `tinhtrang` varchar(50) DEFAULT '0',
  `type` varchar(50) DEFAULT 'newsletter',
  `ngaytao` int(11) DEFAULT 0,
  `ngaysua` int(11) DEFAULT 0,
  `stt` int(11) DEFAULT 1,
  `hienthi` tinyint(1) DEFAULT 1,
  `diachi` varchar(255) DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_newsletter_type` (`type`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `table_counter` (
  `id` int(10) unsigned NOT NULL AUTO_INCREMENT,
  `tm` int(11) NOT NULL DEFAULT 0,
  `ip` varchar(64) NOT NULL DEFAULT '',
  PRIMARY KEY (`id`),
  KEY `idx_counter_ip_tm` (`ip`, `tm`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `table_user_online` (
  `session` varchar(128) NOT NULL,
  `time` int(11) NOT NULL DEFAULT 0,
  `ip` varchar(64) NOT NULL DEFAULT '',
  PRIMARY KEY (`session`),
  KEY `idx_online_time` (`time`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS `table_setting` (
  `id` int(10) unsigned NOT NULL AUTO_INCREMENT,
  `options` text DEFAULT NULL,
  `mastertool` text DEFAULT NULL,
  `headjs` text DEFAULT NULL,
  `bodyjs` text DEFAULT NULL,
  `tenvi` varchar(255) DEFAULT 'TITKUL',
  `tenen` varchar(255) DEFAULT 'TITKUL',
  `analytics` text DEFAULT NULL,
  PRIMARY KEY (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE OR REPLACE SQL SECURITY INVOKER VIEW `titkul_public_api_config` AS
SELECT
  CASE WHEN JSON_VALID(`options`) THEN JSON_UNQUOTE(JSON_EXTRACT(`options`, '$.hotline')) ELSE NULL END AS hotline,
  CASE WHEN JSON_VALID(`options`) THEN JSON_UNQUOTE(JSON_EXTRACT(`options`, '$.zalo')) ELSE NULL END AS zalo
FROM `table_setting`
ORDER BY `id` DESC
LIMIT 1;
