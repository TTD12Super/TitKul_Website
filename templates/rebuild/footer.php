<?php
$tk_site_name = !empty($footer['ten' . $lang]) ? $footer['ten' . $lang] : (!empty($setting['ten' . $lang]) ? $setting['ten' . $lang] : 'Công ty Cổ phần TITKUL');
$tk_site_address = !empty($optsetting['diachi']) ? $optsetting['diachi'] : '572/14B Âu Cơ, Phường Bảy Hiền, TP. Hồ Chí Minh';
$tk_site_phone_footer = !empty($optsetting['dienthoai']) ? $optsetting['dienthoai'] : '(028) 7778.7972';
$tk_site_hotline_footer = !empty($optsetting['hotline']) ? $optsetting['hotline'] : '094.242.9989';
$tk_site_email_footer = !empty($optsetting['email']) ? $optsetting['email'] : 'support@titkul.com';
$tk_footer_product_source = !empty($product) && is_array($product) ? $product : (isset($sanpham_nb) && is_array($sanpham_nb) ? $sanpham_nb : array());
$tk_site_footer_products = tk_site_core_products($tk_footer_product_source, $lang, $sluglang);
?>
<footer class="site-footer">
    <div class="site-footer__accent" aria-hidden="true"></div>
    <div class="site-footer__cta max-w-7xl mx-auto px-6">
        <div class="site-footer__cta-copy">
            <h2>Cùng kiến tạo</h2>
            <p>Đội ngũ TITKUL sẵn sàng lắng nghe nhu cầu và cùng bạn tìm hướng triển khai phù hợp.</p>
        </div>
        <a class="site-footer__cta-button" href="lien-he">Trao đổi với TITKUL <span aria-hidden="true">↗</span></a>
    </div>
    <div class="site-footer__main max-w-7xl mx-auto px-6">
        <section class="site-footer__identity">
            <a class="site-footer__brand" href="/" aria-label="TITKUL, trang chủ"><img src="<?= tk_site_e($tk_site_logo) ?>" alt="TITKUL"></a>
            <p class="site-footer__statement">Công ty Cổ phần TITKUL — Phần mềm, AI và AIoT phục vụ chuyển đổi số giáo dục.</p>
            <p class="site-footer__address"><span>VĂN PHÒNG</span><?= tk_site_e($tk_site_address) ?></p>
        </section>
        <nav class="site-footer__links" aria-label="Sản phẩm">
            <h2><span>01</span>Sản phẩm</h2>
            <?php foreach ($tk_site_footer_products as $item) { ?>
                <a href="<?= tk_site_e($item['href']) ?>"><?= tk_site_e($item['card_title']) ?><span aria-hidden="true">↗</span></a>
            <?php } ?>
        </nav>
        <nav class="site-footer__links" aria-label="Khám phá">
            <h2><span>02</span>Khám phá</h2>
            <a href="gioi-thieu-titkul">Giới thiệu TITKUL<span aria-hidden="true">↗</span></a>
            <a href="case-study">Câu chuyện triển khai<span aria-hidden="true">↗</span></a>
            <a href="tin-tuc">Tin tức<span aria-hidden="true">↗</span></a>
            <a href="video">Thư viện video<span aria-hidden="true">↗</span></a>
        </nav>
        <section class="site-footer__contact">
            <h2><span>03</span>Kết nối</h2>
            <a href="tel:<?= tk_site_e(preg_replace('/[^0-9+]/', '', $tk_site_phone_footer)) ?>"><?= tk_site_e($tk_site_phone_footer) ?></a>
            <a class="site-footer__hotline" href="tel:<?= tk_site_e(preg_replace('/[^0-9+]/', '', $tk_site_hotline_footer)) ?>">Hotline · <?= tk_site_e($tk_site_hotline_footer) ?></a>
            <a href="mailto:<?= tk_site_e($tk_site_email_footer) ?>"><?= tk_site_e($tk_site_email_footer) ?></a>
            <div class="site-footer__social">
                <?php if (!empty($optsetting['zalo'])) { ?><a class="site-footer__social-icon" href="https://zalo.me/<?= tk_site_e(preg_replace('/[^0-9]/', '', $optsetting['zalo'])) ?>" target="_blank" rel="noopener noreferrer" aria-label="Zalo"><svg viewBox="0 0 40 40" aria-hidden="true"><path d="M7 8.5A5.5 5.5 0 0 1 12.5 3h15A5.5 5.5 0 0 1 33 8.5v13a5.5 5.5 0 0 1-5.5 5.5H19l-8 7v-7.2A5.5 5.5 0 0 1 7 21.5z" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linejoin="round"/><text x="9" y="19" fill="currentColor" font-size="9" font-weight="700" font-family="Arial,sans-serif">Zalo</text></svg></a><?php } ?>
                <?php if (!empty($optsetting['fanpage'])) { ?><a class="site-footer__social-icon" href="<?= tk_site_e($optsetting['fanpage']) ?>" target="_blank" rel="noopener noreferrer" aria-label="Facebook"><svg viewBox="0 0 32 32" aria-hidden="true"><path d="M18.5 28V17.3h3.6l.5-4.2h-4.1v-2.7c0-1.2.3-2 2.1-2h2.2V4.6c-.4-.1-1.7-.2-3.2-.2-3.2 0-5.4 1.9-5.4 5.5v3.1h-3.6v4.2h3.6V28z" fill="currentColor"/></svg></a><?php } ?>
                <?php if (!empty($optsetting['youtube'])) { ?><a href="<?= tk_site_e($optsetting['youtube']) ?>" target="_blank" rel="noopener noreferrer">YouTube <span aria-hidden="true">↗</span></a><?php } ?>
            </div>
        </section>
    </div>
    <div class="site-footer__bottom"><div class="max-w-7xl mx-auto px-6"><span>© <?= date('Y') ?> <?= tk_site_e($tk_site_name) ?>. All rights reserved.</span><span>Giải pháp chuyển đổi số thông minh</span></div></div>
</footer>
<?php if (empty($tk_site_footer_only)) { ?>
<?php
$tk_coverflow_products = array_slice($tk_site_footer_products, 0, 4);
$tk_coverflow_products[] = array('title' => 'Ngày hội Chuyển đổi số · 10/10/2026', 'badge' => 'Offline thực tế', 'description' => 'TITKUL tham gia và đồng hành cùng trường học, đối tác và cộng đồng.', 'images' => array('assets/images/titkul/practical/digital-transformation-event.png'));
$tk_coverflow_products[] = array('title' => 'Tập huấn giáo viên trực tiếp', 'badge' => 'Offline thực tế', 'description' => 'Hướng dẫn thao tác cùng thầy cô tại trường.', 'images' => array('assets/images/titkul/practical/school-training.png'));
?>
<div id="tkFeatOverlay" class="fixed inset-0 z-[200] hidden items-center justify-center bg-tk-navy/75 backdrop-blur-md p-4 sm:p-6" role="dialog" aria-modal="true" aria-labelledby="cfHeading">
    <button id="cfClose" type="button" aria-label="Đóng trình chiếu" class="absolute top-5 right-5 sm:top-6 sm:right-6 w-11 h-11 rounded-full bg-white text-tk-navy shadow-lg text-xl hover:bg-tk-red hover:text-white transition cursor-pointer">×</button>
    <div class="w-full max-w-6xl space-y-5 sm:space-y-6">
        <div class="text-center text-white space-y-1"><p class="text-[11px] font-bold uppercase tracking-[0.2em] text-sky-200">TITKUL · Trải nghiệm thực tế</p><h2 id="cfHeading" class="text-2xl sm:text-3xl font-extrabold">Xoay &amp; khám phá hệ sinh thái</h2></div>
        <div class="tk-coverflow-stage relative h-[400px] sm:h-[440px]" id="cfStage">
            <?php foreach ($tk_coverflow_products as $index => $item) { $cover_image = $item['images'][0] ?? 'assets/images/titkul/titkul-company-logo.png'; ?>
            <article class="tk-cf-slide rounded-3xl overflow-hidden bg-white border border-tk-line shadow-[0_24px_70px_rgba(7,27,67,0.22)]" data-cf-idx="<?= (int)$index ?>">
                <div class="px-5 py-3.5 flex items-center justify-between border-b border-tk-line"><span class="text-[11px] font-bold uppercase tracking-widest text-tk-blue"><?= tk_site_e($item['badge']) ?></span><span class="text-xs font-bold text-tk-muted"><?= str_pad((string)($index + 1), 2, '0', STR_PAD_LEFT) ?> / <?= str_pad((string)count($tk_coverflow_products), 2, '0', STR_PAD_LEFT) ?></span></div>
                <div class="p-4 flex items-center justify-center bg-tk-mist h-[240px] sm:h-[280px]"><img src="<?= tk_site_e($cover_image) ?>" alt="<?= tk_site_e($item['title'] ?? $item['card_title']) ?>" class="max-h-full w-auto max-w-full object-contain rounded-xl shadow"></div>
                <div class="p-4 sm:p-5 text-center"><h3 class="text-lg font-extrabold text-tk-navy"><?= tk_site_e($item['title'] ?? $item['card_title']) ?></h3><p class="text-xs text-tk-muted mt-1"><?= tk_site_e($item['description']) ?></p></div>
            </article>
            <?php } ?>
        </div>
        <div class="flex items-center justify-center gap-4"><button id="cfPrev" type="button" aria-label="Ảnh trước" class="w-11 h-11 rounded-full bg-white text-tk-navy shadow-lg text-lg hover:bg-tk-blue hover:text-white transition cursor-pointer">←</button><div id="cfDots" class="flex items-center gap-2" aria-label="Chọn ảnh"></div><button id="cfNext" type="button" aria-label="Ảnh tiếp theo" class="w-11 h-11 rounded-full bg-white text-tk-navy shadow-lg text-lg hover:bg-tk-blue hover:text-white transition cursor-pointer">→</button></div>
    </div>
</div>
<div id="tkPhotoModal" class="fixed inset-0 z-[210] hidden items-center justify-center bg-tk-navy/80 backdrop-blur-md p-4 sm:p-6" role="dialog" aria-modal="true" aria-label="Ảnh phóng to">
    <div class="relative max-w-5xl w-full rounded-3xl bg-white p-3 shadow-2xl"><button id="photoClose" type="button" aria-label="Đóng ảnh" class="absolute -top-3 -right-3 z-10 w-10 h-10 rounded-full bg-white text-tk-navy shadow-lg text-xl hover:bg-tk-red hover:text-white transition cursor-pointer">×</button><img id="photoImg" src="" alt="" class="w-full max-h-[76vh] object-contain rounded-2xl bg-tk-mist"><p id="photoCaption" class="px-3 pt-3 pb-1 text-center text-sm font-bold text-tk-navy"></p></div>
</div>
<div id="tkVideoModal" class="fixed inset-0 z-[210] hidden items-center justify-center bg-tk-navy/80 backdrop-blur-md p-4 sm:p-6" role="dialog" aria-modal="true" aria-labelledby="vidTitle">
    <div class="relative w-full max-w-4xl rounded-3xl overflow-hidden bg-white shadow-2xl p-2"><button id="vidClose" type="button" aria-label="Đóng video" class="absolute top-4 right-4 z-10 w-10 h-10 rounded-full bg-white text-tk-navy shadow text-xl hover:bg-tk-red hover:text-white transition cursor-pointer">×</button><div id="tkVideoPlayer" class="relative aspect-video bg-tk-mist rounded-2xl overflow-hidden"><img id="vidImg" src="" alt="" class="w-full h-full object-cover"><button id="vidPlay" type="button" class="absolute inset-0 grid place-items-center bg-tk-navy/20 text-white"><span class="px-6 py-3 rounded-full bg-tk-red font-bold text-sm shadow-xl">▶ Phát video</span></button></div><div class="p-4"><h3 id="vidTitle" class="text-lg font-extrabold text-tk-navy"></h3></div></div>
</div>
<?php } ?>
