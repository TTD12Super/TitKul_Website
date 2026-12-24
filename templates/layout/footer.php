<?php
/*
 * FOOTER (titkul) - 3 cột
 * Cột 1: logo + thông tin công ty ($footer static / $optsetting) + social ($social1)
 * Cột 2: TRUY CẬP NHANH
 * Cột 3: THEO DÕI (Zalo OA + Facebook + Youtube)
 * youtube đọc từ JSON options: $optsetting['youtube'] (thêm ở Phase 2)
 */
$tk_footer_name = !empty($footer['ten' . $lang]) ? $footer['ten' . $lang] : (!empty($setting['ten' . $lang]) ? $setting['ten' . $lang] : 'Công ty Cổ phần TITKUL');
$tk_footer_address = !empty($optsetting['diachi']) ? $optsetting['diachi'] : '572/14B Âu Cơ, Phường Bảy Hiền, Tp. Hồ Chí Minh';
$tk_footer_phone = !empty($optsetting['dienthoai']) ? $optsetting['dienthoai'] : '(028) 7778.7972';
$tk_footer_hotline = !empty($optsetting['hotline']) ? $optsetting['hotline'] : '094.242.9989';
$tk_footer_email = !empty($optsetting['email']) ? $optsetting['email'] : 'support@titkul.com';
?>
<div class="tk-footer tw:bg-slate-950 tw:text-slate-100" id="background-footer">
    <div class="fixwidth tw:mx-auto tw:max-w-7xl tw:px-5 tw:py-8">
        <div class="row tw:gap-y-8">

            <!-- Cột 1: Thông tin công ty -->
            <div class="col-md-5 tk-foot-col">
                <a class="tk-foot-logo tw:inline-flex tw:rounded-xl tw:bg-white<?= !empty($tk_brand_logo_is_fallback) ? ' tk-foot-logo--fallback' : '' ?>" href="" title="<?= htmlspecialchars($setting['ten' . $lang], ENT_QUOTES, 'UTF-8') ?>">
                    <img onerror="this.onerror=null;this.src='assets/images/titkul/titkul-company-logo.png';"
                        src="<?= htmlspecialchars($tk_brand_logo, ENT_QUOTES, 'UTF-8') ?>" alt="<?= htmlspecialchars($setting['ten' . $lang], ENT_QUOTES, 'UTF-8') ?>" />
                </a>
                <!-- <div class="tk-foot-company">
                    <?php if (!empty($footer['noidung' . $lang])) { ?>
                        <?= htmlspecialchars_decode($footer['noidung' . $lang]) ?>
                    <?php } else { ?>
                        <div class="tk-foot-name"><?= !empty($footer['ten' . $lang]) ? $footer['ten' . $lang] : $setting['ten' . $lang] ?></div>
                        <?php if (!empty($optsetting['diachi'])) { ?><p><i class="fas fa-map-marker-alt"></i> <?= $optsetting['diachi'] ?></p><?php } ?>
                        <?php if (!empty($optsetting['hotline'])) { ?><p><i class="fas fa-phone-alt"></i> <?= $optsetting['hotline'] ?><?= !empty($optsetting['dienthoai']) ? ' - ' . $optsetting['dienthoai'] : '' ?></p><?php } ?>
                        <?php if (!empty($optsetting['email'])) { ?><p><i class="fas fa-envelope"></i> <?= $optsetting['email'] ?></p><?php } ?>
                    <?php } ?>
                </div>
                <?php if (!empty($social1)) { ?>
                    <div class="tk-foot-social">
                        <?php foreach ($social1 as $v) { ?>
                            <a href="<?= $v['link'] ?>" target="_blank" rel="nofollow" title="<?= $v['ten' . $lang] ?>">
                                <img onerror="this.src='<?= THUMBS ?>/32x32x2/assets/images/noimage.png';"
                                    src="<?= THUMBS ?>/0x32x2/<?= UPLOAD_PHOTO_L . $v['photo'] ?>" alt="<?= $v['ten' . $lang] ?>" />
                            </a>
                        <?php } ?>
                    </div>
                <?php } ?> -->
                <div class="tk-foot-contact">
                    <p><?= htmlspecialchars($tk_footer_name, ENT_QUOTES, 'UTF-8') ?></p>
                    <p><?= htmlspecialchars($tk_footer_address, ENT_QUOTES, 'UTF-8') ?></p>
                    <p>Tel: <a href="tel:<?= preg_replace('/[^0-9+]/', '', $tk_footer_phone) ?>"><?= htmlspecialchars($tk_footer_phone, ENT_QUOTES, 'UTF-8') ?></a> · <a href="tel:<?= preg_replace('/[^0-9+]/', '', $tk_footer_hotline) ?>"><?= htmlspecialchars($tk_footer_hotline, ENT_QUOTES, 'UTF-8') ?></a></p>
                    <p>Email: <a href="mailto:<?= htmlspecialchars($tk_footer_email, ENT_QUOTES, 'UTF-8') ?>"><?= htmlspecialchars($tk_footer_email, ENT_QUOTES, 'UTF-8') ?></a></p>
                </div>
            </div>

            <!-- Cột 2: Truy cập nhanh -->
            <div class="col-md-3 tk-foot-col">
                <div class="tk-foot-title">Truy Cập Nhanh</div>
                <ul class="tk-foot-links tw:space-y-2">
                    <li><a href=""><i class="fas fa-angle-right"></i> Trang chủ</a></li>
                    <li><a href="san-pham"><i class="fas fa-angle-right"></i> Sản phẩm</a></li>
                    <li><a href="case-study"><i class="fas fa-angle-right"></i> Câu chuyện triển khai</a></li>
                    <li><a href="gioi-thieu-titkul"><i class="fas fa-angle-right"></i> Về TITKUL</a></li>
                    <li><a href="van-ban-phap-ly"><i class="fas fa-angle-right"></i> Văn bản pháp lý</a></li>
                    <li><a href="tin-tuc"><i class="fas fa-angle-right"></i> Tin tức</a></li>
                    <li><a href="lien-he"><i class="fas fa-angle-right"></i> Liên hệ</a></li>
                </ul>
            </div>

            <!-- Cột 3: Theo dõi -->
            <div class="col-md-4 tk-foot-col">
                <div class="tk-foot-title">Theo Dõi Chúng Tôi</div>
                <div class="tk-foot-follow">
                    <?php if (!empty($optsetting['zalo'])) { ?>
                        <a class="tk-follow-item" href="https://zalo.me/<?= preg_replace('/[^0-9]/', '', $optsetting['zalo']) ?>" target="_blank" rel="nofollow" title="Zalo OA">
                            <i class="fas fa-comment-dots"></i> Zalo OA
                        </a>
                    <?php } ?>
                    <?php if (!empty($optsetting['fanpage'])) { ?>
                        <a class="tk-follow-item" href="<?= $optsetting['fanpage'] ?>" target="_blank" rel="nofollow" title="Facebook">
                            <i class="fab fa-facebook-f"></i> Facebook
                        </a>
                    <?php } ?>
                    <?php if (!empty($optsetting['youtube'])) { ?>
                        <a class="tk-follow-item" href="<?= $optsetting['youtube'] ?>" target="_blank" rel="nofollow" title="Youtube">
                            <i class="fab fa-youtube"></i> Youtube
                        </a>
                    <?php } ?>
                </div>
            </div>
        </div>
    </div>
</div>

<div class="tk-foot-bottom">
    <div class="fixwidth d-flex justify-content-between flex-wrap tw:mx-auto tw:max-w-7xl tw:items-center tw:gap-3 tw:px-5 tw:py-4">
        <div style="font-size: 13px; color: #fff;">Copyright © <?= date('Y') ?> <?= htmlspecialchars($tk_footer_name, ENT_QUOTES, 'UTF-8') ?> · All rights reserved.</div>
    </div>
</div>
<div class="google-maps">
    <?= $optsetting['toado_iframe'] ?>
</div>
