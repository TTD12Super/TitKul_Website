<!DOCTYPE html>
<html lang="<?= $config['website']['lang-doc'] ?>">

<head>
    <?php include TEMPLATE . LAYOUT . "head.php"; ?>
    <?php include TEMPLATE . LAYOUT . "css.php"; ?>
</head>

<body class="<?= $source == 'index' ? 'tk-home-body' : 'tk-inner-body' ?>">

    <div id="wrapper">
        <!-- <div id="preloader">
            <div class="spinner">
                <div class="rect1"></div>
                <div class="rect2"></div>
                <div class="rect3"></div>
                <div class="rect4"></div>
                <div class="rect5"></div>
            </div>
        </div> -->
        <div class="content1">
            <?php
            include TEMPLATE . LAYOUT . "seo.php";
            include TEMPLATE . LAYOUT . "menu.php";
            include TEMPLATE . LAYOUT . "slide.php";

            if ($source == 'index') {
                include TEMPLATE . "index/section-ecosystem.php";
                include TEMPLATE . "index/section-practical.php";
                include TEMPLATE . "index/section-products.php";
                ?>
                <section class="tk-home-contact-band" aria-labelledby="tk-home-contact-title">
                    <div class="tk-home-contact-band__inner">
                        <div>
                            <span class="tk-home-contact-band__eyebrow">CÙNG TRAO ĐỔI</span>
                            <h2 id="tk-home-contact-title">Bắt đầu hành trình số hóa cùng TITKUL</h2>
                            <p>Chia sẻ nhu cầu của nhà trường để đội ngũ TITKUL tư vấn giải pháp phù hợp.</p>
                        </div>
                        <a href="lien-he" class="tk-home-contact-band__link">Kết nối với chúng tôi <span aria-hidden="true">→</span></a>
                    </div>
                </section>
                <?php
            }

            /* Landing page sections are included above the legacy page content. */
            if ($source != 'index') {
                $__hideBread = ($source == 'static' || $source == 'contact');
                if (!$__hideBread && $source == 'news' && in_array(@$type, ['tin-tuc', 'huong-dan']) && empty($_GET['id'])) $__hideBread = true;
                if (!$__hideBread && $source == 'news' && !empty($_GET['id'])) $__hideBread = true;
                if (!$__hideBread) include TEMPLATE . LAYOUT . "breadcrumb.php";
                ?>
                <main class="wrap-home w-clear tk-site-body tw:relative tw:min-h-[45vh] tw:bg-slate-50 tw:pb-16 tw:text-slate-800">
                    <?php include TEMPLATE . $template . "_tpl.php"; ?>
                </main>
                <?php
                include TEMPLATE . LAYOUT . "footer.php";
            }

            if ($source == 'index') include TEMPLATE . LAYOUT . "footer.php";
            include TEMPLATE . LAYOUT . "bonut.php";
            include TEMPLATE . LAYOUT . "nhantin_btn.php";
            include TEMPLATE . LAYOUT . "modal.php";

            include TEMPLATE . LAYOUT . "js.php";
            // if($deviceType=='mobile') include TEMPLATE.LAYOUT."phone.php";
            ?>
        </div>
    </div>

</body>

</html>
