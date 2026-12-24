<?php
$tk_static_title = !empty($static['ten' . $lang]) ? tk_site_text($static['ten' . $lang]) : (!empty($title_crumb) ? tk_site_text($title_crumb) : 'Câu chuyện & tầm nhìn TITKUL');
$tk_static_photo = !empty($static['photo']) ? tk_site_image($static['photo'], UPLOAD_NEWS_L, 'assets/images/titkul/practical/titkul-solutions-booth.png') : 'assets/images/titkul/practical/titkul-solutions-booth.png';
$tk_static_body = !empty($static['noidung' . $lang]) ? htmlspecialchars_decode((string)$static['noidung' . $lang]) : '';
$tk_static_intro = !empty($mota_page) ? tk_site_text($mota_page) : '';
$tk_static_address = !empty($optsetting['diachi']) ? $optsetting['diachi'] : '572/14B Âu Cơ, Phường Bảy Hiền, TP. Hồ Chí Minh';
$tk_static_phone = !empty($optsetting['dienthoai']) ? $optsetting['dienthoai'] : '(028) 7778.7972';
$tk_static_email = !empty($optsetting['email']) ? $optsetting['email'] : 'support@titkul.com';
include __DIR__ . '/prototype-views/static.php';
if ($tk_static_body !== '') { ?>
  <section class="max-w-7xl mx-auto px-6 py-16 sm:py-20"><div class="grid lg:grid-cols-12 gap-8"><div class="lg:col-span-4"><p class="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue">Nội dung chính thức</p><h2 class="mt-2 text-2xl sm:text-3xl font-extrabold text-tk-navy"><?= tk_site_e($tk_static_title) ?></h2></div><div class="lg:col-span-8 rich-content rounded-3xl border border-tk-line bg-white p-6 sm:p-9"><?= $tk_static_body ?></div></div></section>
<?php } ?>
