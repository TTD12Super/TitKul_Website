<?php
$tk_is_source_landing = (string)$source === 'index' && (string)($com ?? '') !== 'current-home';
$tk_rebuild_sources = array('news', 'product', 'static', 'contact', 'video');
$tk_use_rebuild = in_array((string)$source, $tk_rebuild_sources, true) || ((string)$source === 'index' && (string)($com ?? '') === 'current-home');
?>
<!doctype html>
<html lang="<?= htmlspecialchars($lang ?? 'vi', ENT_QUOTES, 'UTF-8') ?>">
<head>
    <?php include TEMPLATE . LAYOUT . 'head.php'; ?>
    <?php if ($tk_use_rebuild) { ?>
        <link rel="preload" href="assets/fonts/SFProDisplay-Regular.woff2" as="font" type="font/woff2" crossorigin>
        <link rel="stylesheet" href="deliverables/titkul-ui-redesign/tailwind.css?v=20261222-exact-prototype">
        <link rel="stylesheet" href="assets/css/titkul-live.css?v=20261222-feedback-round4">
        <?php if (!empty($setting['headjs'])) { ?><?= htmlspecialchars_decode($setting['headjs']) ?><?php } ?>
        <?php include TEMPLATE . LAYOUT . 'strucdata.php'; ?>
    <?php } else { ?>
        <?php include TEMPLATE . LAYOUT . 'css.php'; ?>
        <?php if ($tk_is_source_landing) { ?>
            <link rel="stylesheet" href="assets/css/titkul-tailwind.css?v=20261222-landing-source">
            <link rel="stylesheet" href="assets/css/titkul-landing-intro.css?v=20261223-requested-home-edits">
            <link rel="stylesheet" href="assets/css/titkul-live.css?v=20261222-feedback-round4">
        <?php } ?>
    <?php } ?>
</head>
<body class="<?= $tk_use_rebuild ? 'site-shell bg-white text-tk-ink antialiased' : ($tk_is_source_landing ? 'tk-home-body' : 'legacy-shell') ?>">
<?php if ($tk_use_rebuild) { ?>
    <?php include TEMPLATE . 'rebuild/helpers.php'; ?>
    <?php include TEMPLATE . 'rebuild/header.php'; ?>
    <?php
    $tk_public_template = array(
        'index' => 'home.php',
        'news' => 'news.php',
        'product' => 'product.php',
        'static' => 'static.php',
        'contact' => 'contact.php',
        'video' => 'video.php',
    );
    include TEMPLATE . 'rebuild/' . $tk_public_template[$source];
    ?>
    <?php include TEMPLATE . 'rebuild/footer.php'; ?>
    <?php include TEMPLATE . 'rebuild/scripts.php'; ?>
<?php } elseif ($tk_is_source_landing) { ?>
    <?php include TEMPLATE . 'rebuild/landing-source.php'; ?>
<?php } else { ?>
    <?php include TEMPLATE . LAYOUT . 'menu.php'; ?>
    <?php include TEMPLATE . $template . '_tpl.php'; ?>
    <?php include TEMPLATE . LAYOUT . 'footer.php'; ?>
    <?php include TEMPLATE . LAYOUT . 'js.php'; ?>
<?php } ?>
</body>
</html>
