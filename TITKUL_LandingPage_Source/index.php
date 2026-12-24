<?php
// Local preview entrypoint for the recovered TITKUL landing page.
define('SOURCES', dirname(__DIR__) . '/sources/');

$source = 'index';
$lang = 'vi';
$logo = array();
$optsetting = array();
$setting = array();
$com = 'index';
?>
<!doctype html>
<html lang="vi">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <meta name="theme-color" content="#ffffff">
    <title>TITKUL — Giải pháp số cho giáo dục</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Mulish:wght@400;500;600;700;800&display=swap" rel="stylesheet">
    <link rel="stylesheet" href="assets/css/titkul-tailwind.css">
    <link rel="stylesheet" href="assets/css/titkul-landing-intro.css">
    <link rel="stylesheet" href="assets/css/titkul-live.css">
    <style>
        html { scroll-behavior: smooth; }
        body { margin: 0; color: #17263a; background: #fff; font-family: Inter, Mulish, sans-serif; }
        img { max-width: 100%; }
    </style>
</head>
<body>
    <?php include __DIR__ . '/templates/layout/menu.php'; ?>
    <?php include __DIR__ . '/templates/layout/slide.php'; ?>
    <?php include __DIR__ . '/templates/index/section-ecosystem.php'; ?>
    <?php include __DIR__ . '/templates/index/section-practical.php'; ?>
    <?php include __DIR__ . '/templates/index/section-products.php'; ?>

    <?php include __DIR__ . '/templates/layout/footer-preview.php'; ?>
</body>
</html>
