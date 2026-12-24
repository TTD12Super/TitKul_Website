<?php
/* 
 * HEADER + MENU  (titkul)
 * Giữ nguyên các class JS-hook: menu_cap_cha, icon_menu_mobi,
 * menu_baophu, menu_mobi_add, header_logo  -> menu mobile tự chạy.
 * Dropdown đọc: $splistmenu (san-pham), $tinhnang_menu, $huongdan_menu
 * (khai trong sources/allpage.php).
 */
$tk_brand_logo_is_fallback = empty($logo['photo']) || !is_file(UPLOAD_PHOTO_L . $logo['photo']);
$tk_brand_logo = !$tk_brand_logo_is_fallback
    ? UPLOAD_PHOTO_L . $logo['photo']
    : 'assets/images/titkul/titkul-company-logo.png';
$tk_header_hotline = !empty($optsetting['hotline']) ? trim($optsetting['hotline']) : '094.242.9989';
$tk_header_hotline_link = preg_replace('/[^0-9]/', '', $tk_header_hotline);
?>
<?php if ($source == 'index') { ?>
<?php
$tk_home_email = !empty($optsetting['email']) ? trim($optsetting['email']) : 'kinhdoanh@titkul.com';
$tk_home_nav = array(
    array('label' => 'Trang chủ', 'href' => 'trang-chu', 'active' => false),
    array('label' => 'Giới thiệu', 'href' => 'gioi-thieu-titkul', 'active' => false),
    array('label' => 'Sản phẩm', 'href' => 'san-pham', 'active' => false),
    array('label' => 'Câu chuyện', 'href' => 'case-study', 'active' => false),
    array('label' => 'Tin tức', 'href' => 'tin-tuc', 'active' => false),
    array('label' => 'Video', 'href' => 'video', 'active' => false),
);
?>
<header class="tk-home-header">
    <div class="tk-home-header__top">
        <div class="tk-home-header__top-inner">
            <span class="tk-home-header__top-note">Phần mềm · AI · AIoT Chuyển đổi số giáo dục</span>
            <div class="tk-home-header__top-contact">
                <a href="mailto:<?= htmlspecialchars($tk_home_email, ENT_QUOTES, 'UTF-8') ?>"><?= htmlspecialchars($tk_home_email, ENT_QUOTES, 'UTF-8') ?></a>
                <a href="tel:<?= htmlspecialchars($tk_header_hotline_link, ENT_QUOTES, 'UTF-8') ?>">Hotline: <?= htmlspecialchars($tk_header_hotline, ENT_QUOTES, 'UTF-8') ?></a>
            </div>
        </div>
    </div>

    <div class="tk-home-header__inner">
        <a class="tk-home-logo" href="#tk-home-hero" aria-label="TITKUL, về đầu trang">
            <img src="assets/images/titkul/titkul-company-logo.png"
                alt="TITKUL - Giải pháp chuyển đổi số thông minh" />
        </a>

        <button class="tk-home-menu-toggle" type="button" aria-controls="tk-home-nav" aria-expanded="false" aria-label="Mở menu điều hướng">
            <span></span><span></span><span></span>
        </button>

        <nav class="tk-home-nav" id="tk-home-nav" aria-label="Điều hướng chính" aria-hidden="true">
            <?php foreach ($tk_home_nav as $item) { ?>
                <a href="<?= htmlspecialchars($item['href'], ENT_QUOTES, 'UTF-8') ?>"<?= $item['active'] ? ' aria-current="page"' : '' ?>><?= htmlspecialchars($item['label'], ENT_QUOTES, 'UTF-8') ?></a>
            <?php } ?>
            <a class="tk-home-header-cta tk-home-nav__mobile-cta" href="lien-he">
                Liên hệ tư vấn <span class="tk-home-cta-arrow" aria-hidden="true">→</span>
            </a>
        </nav>

        <a class="tk-home-header-cta" href="lien-he" aria-label="Liên hệ tư vấn với TITKUL">
            Liên hệ tư vấn <span class="tk-home-cta-arrow" aria-hidden="true">→</span>
        </a>
    </div>
</header>
<script>
(function () {
    var header = document.querySelector('.tk-home-header');
    if (!header) return;
    var toggle = header.querySelector('.tk-home-menu-toggle');
    var nav = header.querySelector('.tk-home-nav');
    if (!toggle || !nav) return;

    function setMenuOpen(isOpen) {
        toggle.setAttribute('aria-expanded', isOpen ? 'true' : 'false');
        toggle.setAttribute('aria-label', isOpen ? 'Đóng menu điều hướng' : 'Mở menu điều hướng');
        var isMobileViewport = window.matchMedia && window.matchMedia('(max-width: 900px)').matches;
        nav.setAttribute('aria-hidden', isOpen || !isMobileViewport ? 'false' : 'true');
        nav.classList.toggle('is-open', isOpen);
    }

    function syncMenuViewport() {
        var isMobileViewport = window.matchMedia && window.matchMedia('(max-width: 900px)').matches;
        toggle.setAttribute('aria-expanded', 'false');
        nav.setAttribute('aria-hidden', isMobileViewport ? 'true' : 'false');
        nav.classList.remove('is-open');
    }

    syncMenuViewport();
    if (window.matchMedia) {
        var mobileQuery = window.matchMedia('(max-width: 900px)');
        if (mobileQuery.addEventListener) mobileQuery.addEventListener('change', syncMenuViewport);
        else if (mobileQuery.addListener) mobileQuery.addListener(syncMenuViewport);
    }
    toggle.addEventListener('click', function () {
        setMenuOpen(toggle.getAttribute('aria-expanded') !== 'true');
    });
    nav.addEventListener('click', function (event) {
        if (event.target.closest('a')) setMenuOpen(false);
    });
    document.addEventListener('click', function (event) {
        if (!header.contains(event.target)) setMenuOpen(false);
    });
    document.addEventListener('keydown', function (event) {
        if (event.key === 'Escape' && toggle.getAttribute('aria-expanded') === 'true') {
            setMenuOpen(false);
            toggle.focus();
        }
    });
})();
</script>
<?php } else { ?>
<div class="tk-header-wrap">

    <!-- ===== TOP BAR ===== -->
    <div class="tk-topbar tw:bg-slate-900 tw:text-white">
        <div class="fixwidth d-flex justify-content-between align-items-center tw:mx-auto tw:flex tw:min-h-10 tw:max-w-7xl tw:items-center tw:justify-between tw:px-5">
            <div class="tk-top-left">
                <a class="tk-top-phone tw:inline-flex tw:items-center tw:gap-2 tw:font-medium tw:transition-colors tw:hover:text-blue-200 tw:focus-visible:ring-2 tw:focus-visible:ring-white" href="tel:<?= htmlspecialchars($tk_header_hotline_link, ENT_QUOTES, 'UTF-8') ?>">
                    <i class="fas fa-phone-alt"></i> <?= htmlspecialchars($tk_header_hotline, ENT_QUOTES, 'UTF-8') ?>
                </a>
            </div>
            <div class="tk-top-right">
                <a class="tk-top-hdsd tw:rounded-full tw:bg-blue-700 tw:px-4 tw:py-1.5 tw:text-sm tw:font-semibold tw:text-white tw:transition-colors tw:hover:bg-blue-800 tw:focus-visible:ring-4 tw:focus-visible:ring-blue-300/50" href="lien-he" title="Liên hệ TITKUL">
                    <i class="fas fa-arrow-right"></i> Liên hệ TITKUL
                </a>
            </div>
        </div>
    </div>

    <!--  HEADER CHÍNH (logo + menu)  -->
    <div class="tk-header tw:border-b tw:border-slate-100 tw:bg-white tw:shadow-sm">
        <div class="fixwidth d-flex justify-content-between align-items-center flex-wrap tw:mx-auto tw:min-h-20 tw:max-w-7xl tw:items-center tw:gap-4 tw:px-5">

            <!-- Logo -->
            <div class="tk-logo header_left tw:flex tw:shrink-0 tw:items-center">
                <a class="header_logo" href="" title="<?= $setting['ten' . $lang] ?>">
                    <img class="tw:h-16 tw:w-56 tw:object-cover tw:object-center" onerror="this.onerror=null;this.src='assets/images/titkul/titkul-company-logo.png';"
                        src="<?= htmlspecialchars($tk_brand_logo, ENT_QUOTES, 'UTF-8') ?>" alt="<?= htmlspecialchars($setting['ten' . $lang], ENT_QUOTES, 'UTF-8') ?>" />
                </a>
            </div>

            <!-- Nút hamburger (mobile) -->
            <button class="menu_mobi tk-burger tw:cursor-pointer tw:rounded-xl tw:border-0 tw:bg-transparent tw:p-2 tw:transition-colors tw:hover:bg-blue-50 tw:focus-visible:ring-4 tw:focus-visible:ring-blue-600/20"
                type="button" aria-label="Mở menu điều hướng" aria-controls="menu_mobi_add" aria-expanded="false">
                <span class="icon_menu_mobi"><i class="fas fa-bars" aria-hidden="true"></i></span>
            </button>

            <!-- MENU CHÍNH -->
            <nav class="tk-nav">
                <ul class="menu_cap_cha tk-menu d-flex tw:flex tw:items-center tw:gap-1">

                    <li class="menulicha <?= in_array($com, array('', 'index'), true) ? 'active' : '' ?>">
                        <a class="tw:rounded-lg tw:px-3 tw:py-3 tw:transition-colors tw:hover:bg-blue-50 tw:focus-visible:ring-4 tw:focus-visible:ring-blue-600/20" href="" title="Trang chủ">Trang chủ</a>
                    </li>

                    <li class="menulicha <?= $com == 'gioi-thieu-titkul' ? 'active' : '' ?>">
                        <a class="tw:rounded-lg tw:px-3 tw:py-3 tw:transition-colors tw:hover:bg-blue-50 tw:focus-visible:ring-4 tw:focus-visible:ring-blue-600/20" href="gioi-thieu-titkul" title="Giới thiệu">Giới thiệu</a>
                    </li>

                    <li class="menulicha <?= $com == 'san-pham' ? 'active' : '' ?>">
                        <a class="tw:rounded-lg tw:px-3 tw:py-3 tw:transition-colors tw:hover:bg-blue-50 tw:focus-visible:ring-4 tw:focus-visible:ring-blue-600/20" href="san-pham" title="Sản phẩm">Sản phẩm</a>
                    </li>

                    <li class="menulicha <?= $com == 'tinh-nang-noi-bat' ? 'active' : '' ?>">
                        <a class="tw:rounded-lg tw:px-3 tw:py-3 tw:transition-colors tw:hover:bg-blue-50 tw:focus-visible:ring-4 tw:focus-visible:ring-blue-600/20" href="tinh-nang-noi-bat" title="Tính năng">Tính năng</a>
                    </li>

                    <li class="menulicha <?= $com == 'huong-dan-su-dung' ? 'active' : '' ?>">
                        <a class="tw:rounded-lg tw:px-3 tw:py-3 tw:transition-colors tw:hover:bg-blue-50 tw:focus-visible:ring-4 tw:focus-visible:ring-blue-600/20" href="huong-dan-su-dung" title="Hướng dẫn">Hướng dẫn</a>
                    </li>

                    <li class="menulicha <?= $com == 'case-study' ? 'active' : '' ?>">
                        <a class="tw:rounded-lg tw:px-3 tw:py-3 tw:transition-colors tw:hover:bg-blue-50 tw:focus-visible:ring-4 tw:focus-visible:ring-blue-600/20" href="case-study" title="Câu chuyện">Câu chuyện</a>
                    </li>

                    <li class="menulicha <?= $com == 'tin-tuc' ? 'active' : '' ?>">
                        <a class="tw:rounded-lg tw:px-3 tw:py-3 tw:transition-colors tw:hover:bg-blue-50 tw:focus-visible:ring-4 tw:focus-visible:ring-blue-600/20" href="tin-tuc" title="Tin tức">Tin tức</a>
                    </li>
                </ul>
            </nav>
        </div>
    </div>

    <!-- Lớp phủ + ngăn chứa menu mobile (JS append vào .menu_mobi_add) -->
    <div class="menu_baophu"></div>
    <div class="menu_mobi_add" id="menu_mobi_add" aria-hidden="true" inert></div>
</div>

<!-- Spacer chống nhảy layout khi header fixed -->
<div class="tk-header-spacer"></div>
<script>
(function () {
    var wrap = document.querySelector('.tk-header-wrap');
    var header = document.querySelector('.tk-header');
    var spacer = document.querySelector('.tk-header-spacer');
    if (!wrap || !header || !spacer) return;
    function onScroll() {
        if (window.pageYOffset > 140) {
            if (!wrap.classList.contains('tk-sticky')) {
                wrap.classList.add('tk-sticky');
                spacer.style.height = header.offsetHeight + 'px';
            }
        } else {
            wrap.classList.remove('tk-sticky');
            spacer.style.height = '0px';
        }
    }
    window.addEventListener('scroll', onScroll, { passive: true });
    onScroll();
})();
</script>
<?php } ?>
