<?php
$tk_site_logo = !empty($logo['photo']) ? tk_site_image($logo['photo'], UPLOAD_PHOTO_L, 'assets/images/titkul/titkul-company-logo.png') : 'assets/images/titkul/titkul-company-logo.png';
$tk_site_phone = !empty($optsetting['hotline']) ? trim($optsetting['hotline']) : '094.242.9989';
$tk_site_phone_href = preg_replace('/[^0-9+]/', '', $tk_site_phone);
$tk_site_email = !empty($optsetting['email']) ? trim($optsetting['email']) : 'support@titkul.com';
$tk_site_home_url = !empty($config_base) ? $config_base : '/';
$tk_site_nav = array(
    array('label' => 'Trang chủ', 'href' => $tk_site_home_url, 'active' => (string)$source === 'index'),
    array('label' => 'Giới thiệu', 'href' => 'gioi-thieu-titkul', 'active' => (string)$com === 'gioi-thieu-titkul'),
    array('label' => 'Sản phẩm', 'href' => 'san-pham', 'active' => (string)$source === 'product'),
    array('label' => 'Câu chuyện', 'href' => 'case-study', 'active' => (string)$source === 'news' && (string)($type ?? '') === 'case-study'),
    array('label' => 'Tin tức', 'href' => 'tin-tuc', 'active' => (string)$source === 'news' && (string)($type ?? '') !== 'case-study'),
    array('label' => 'Video', 'href' => 'video', 'active' => (string)$source === 'video'),
);
?>
<header class="site-header sticky top-0 z-50 bg-white/95 backdrop-blur-xl border-b border-tk-line" data-site-header>
    <div id="scrollBar" class="h-[2.5px] w-0 bg-gradient-to-r from-tk-blue via-sky-400 to-tk-red transition-all duration-75" aria-hidden="true"></div>
    <?php if ((string)$source !== 'product') { ?><div class="site-header__top border-b border-slate-100 text-[11px] tracking-wider text-tk-muted">
        <div class="site-container site-header__top-inner max-w-7xl mx-auto px-6 h-8 flex items-center justify-between">
            <span class="flex items-center gap-2"><span class="inline-block h-1.5 w-1.5 rounded-full bg-tk-red" aria-hidden="true"></span>Phần mềm · AI · AIoT Chuyển đổi số giáo dục</span>
            <div class="site-header__top-contact flex items-center gap-5">
                <a href="mailto:<?= tk_site_e($tk_site_email) ?>" class="hover:text-tk-blue transition"><?= tk_site_e($tk_site_email) ?></a>
                <a href="tel:<?= tk_site_e($tk_site_phone_href) ?>" class="font-bold text-tk-navy hover:text-tk-red transition">Hotline: <?= tk_site_e($tk_site_phone) ?></a>
            </div>
        </div>
    </div><?php } ?>
    <div class="site-container site-header__main max-w-7xl mx-auto px-5 h-[72px] flex items-center justify-between gap-6">
        <a class="site-brand flex items-center shrink-0 group" href="<?= tk_site_e($tk_site_home_url) ?>" aria-label="TITKUL, về trang chủ">
            <img src="<?= tk_site_e($tk_site_logo) ?>" alt="TITKUL" class="h-11 w-[148px] object-cover transition-transform duration-300 group-hover:scale-105" onerror="this.onerror=null;this.src='/assets/images/titkul/titkul-company-logo.png'">
        </a>
        <button class="site-menu-toggle tk-mobile-only lg:hidden flex flex-col justify-center items-center w-10 h-10 rounded-xl border border-tk-line bg-white cursor-pointer gap-1.5" type="button" aria-controls="site-nav" aria-expanded="false" aria-label="Mở menu">
            <span class="w-5 h-0.5 bg-tk-navy"></span><span class="w-5 h-0.5 bg-tk-navy"></span><span class="w-5 h-0.5 bg-tk-navy"></span>
        </button>
        <nav class="site-nav tk-desktop-only hidden lg:flex items-center gap-7 text-[14px] font-semibold text-slate-600" id="site-nav" aria-label="Điều hướng chính">
            <?php foreach ($tk_site_nav as $item) { ?>
                <a href="<?= tk_site_e($item['href']) ?>" class="py-2 relative hover:text-tk-navy after:content-[''] after:absolute after:left-0 after:bottom-0 after:h-[2px] after:w-0 after:bg-tk-red after:transition-all after:duration-300 hover:after:w-full<?= !empty($item['active']) ? ' text-tk-blue' : '' ?>"<?= !empty($item['active']) ? ' aria-current="page"' : '' ?>><?= tk_site_e($item['label']) ?></a>
            <?php } ?>
            <a class="site-nav__mobile-contact" href="lien-he">Trao đổi với TITKUL <span aria-hidden="true">→</span></a>
        </nav>
        <a class="site-header__contact tk-desktop-only hidden lg:inline-flex group items-center gap-2 px-5 py-2.5 rounded-full bg-tk-blue hover:bg-tk-blue-dark text-white text-sm font-bold shadow-[0_8px_22px_rgba(18,103,204,0.22)] transition-all hover:-translate-y-0.5" href="lien-he"><span class="site-header__contact-label">Liên hệ tư vấn</span><span aria-hidden="true" class="transition-transform group-hover:translate-x-0.5">→</span></a>
    </div>
    <div id="site-mobile-drawer" class="site-mobile-drawer hidden border-t border-tk-line bg-white px-5 py-4 shadow-xl lg:hidden">
        <nav class="flex flex-col divide-y divide-slate-100 text-sm font-semibold text-tk-navy" aria-label="Điều hướng di động">
            <?php foreach ($tk_site_nav as $item) { ?><a href="<?= tk_site_e($item['href']) ?>" class="py-3 flex justify-between"><?= tk_site_e($item['label']) ?><span class="text-tk-red" aria-hidden="true">→</span></a><?php } ?>
            <a href="lien-he" class="mt-3 py-3 text-center rounded-full bg-tk-blue text-white">Liên hệ tư vấn ↗</a>
        </nav>
    </div>
</header>
