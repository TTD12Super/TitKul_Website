<?php
if (!defined('SOURCES')) die('Error');

include TEMPLATE . 'rebuild/helpers.php';
include TEMPLATE . LAYOUT . 'seo.php';
include TEMPLATE . LAYOUT . 'menu.php';
include TEMPLATE . LAYOUT . 'slide.php';
include TEMPLATE . 'index/section-ecosystem.php';
include TEMPLATE . 'index/section-practical.php';
include TEMPLATE . 'index/section-products.php';

$tk_site_logo = !empty($logo['photo'])
    ? tk_site_image($logo['photo'], UPLOAD_PHOTO_L, 'assets/images/titkul/titkul-company-logo.png')
    : 'assets/images/titkul/titkul-company-logo.png';
?>
<?php
$tk_site_footer_only = true;
include TEMPLATE . 'rebuild/footer.php';
unset($tk_site_footer_only);
include TEMPLATE . LAYOUT . 'bonut.php';
include TEMPLATE . LAYOUT . 'modal.php';
include TEMPLATE . LAYOUT . 'js.php';
?>
