-- Run once on the existing Sota MySQL database before enabling FastAPI auth.
-- Existing Sota hashes cannot be verified reliably because libraries/config.php
-- generates a new secret and salt at runtime. Users must set a new password via
-- the email reset flow; the legacy `password` field remains untouched.
ALTER TABLE `table_user`
    ADD COLUMN IF NOT EXISTS `password_hash_v2` VARCHAR(255) NULL DEFAULT NULL;
