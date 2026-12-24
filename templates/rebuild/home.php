<?php
$tk_home_products = tk_site_core_products(isset($sanpham_nb) ? $sanpham_nb : array(), $lang, $sluglang);
$tk_home_website_images = tk_site_demo_images('Website Quản Lý');
$tk_home_hd_images = tk_site_demo_images('HDSchool');
$tk_home_miniapp_images = tk_site_demo_images('MiniApp');
$tk_home_website_image = !empty($tk_home_website_images[0]) ? $tk_home_website_images[0] : 'assets/images/titkul/practical/school-solution-demo.png';
$tk_home_hd_image = !empty($tk_home_hd_images[0]) ? $tk_home_hd_images[0] : $tk_home_website_image;
$tk_home_miniapp_image = $tk_home_miniapp_images[0] ?? 'assets/images/titkul/section-4/miniapp/miniapp-new-01.webp';
include __DIR__ . '/prototype-views/home.php';
?>
