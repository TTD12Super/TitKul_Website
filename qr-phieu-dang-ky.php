<?php
/**
 * Mã QR mở trang Phiếu đăng ký dịch vụ TITKUL (/phieu-dang-ky)
 * - /qr-phieu-dang-ky.php            → PNG hiển thị trực tiếp
 * - /qr-phieu-dang-ky.php?s=10       → kích thước điểm ảnh (4–20, mặc định 8)
 * - /qr-phieu-dang-ky.php?download=1 → tải file về để in
 * URL đích cố định phía server — không nhận data từ ngoài.
 */
session_start();
define('LIBRARIES', './libraries/');
require_once LIBRARIES . "config.php";
require_once './phpqrcode/qrlib.php';

/* URL đích: trang phiếu đăng ký trên chính domain hiện tại */
$targetUrl = $config_base . "phieu-dang-ky";

/* Kích thước điểm ảnh */
$size = (isset($_GET['s']) && is_numeric($_GET['s'])) ? (int)$_GET['s'] : 8;
if ($size < 4) $size = 4;
if ($size > 20) $size = 20;

/* Cache file theo URL + size */
$cacheDir = __DIR__ . '/caches/';
$cacheFile = $cacheDir . 'qr_phieudangky_' . md5($targetUrl . '_' . $size) . '.png';

if (!file_exists($cacheFile)) {
    if (!is_dir($cacheDir)) @mkdir($cacheDir, 0777, true);
    QRcode::png($targetUrl, $cacheFile, QR_ECLEVEL_M, $size, 2);
}

header('Content-Type: image/png');
if (isset($_GET['download'])) {
    header('Content-Disposition: attachment; filename="qr-phieu-dang-ky-titkul.png"');
}
header('Content-Length: ' . filesize($cacheFile));
readfile($cacheFile);
exit;
