<?php
/*
 * HỖ TRỢ LIÊN HỆ — partial tái sử dụng
 * Include: include TEMPLATE . LAYOUT . "hotro_lienhe.php";
 * Hotline + Zalo: lấy từ $optsetting (admin Cài đặt)
 * QR Zalo: đặt ảnh tại assets/images/titkul/zalo-qr.png
 */

$tk_hotline = !empty($optsetting['hotline']) ? $optsetting['hotline'] : '094.242.9989';
$tk_zalo = !empty($optsetting['zalo']) ? $optsetting['zalo']: '';
$tk_zalo_link = !empty($tk_zalo) ? 'https://zalo.me/' . preg_replace('/[^0-9]/', '', $tk_zalo) : '#';
$tk_hotline_digits = preg_replace('/[^0-9+]/', '', $tk_hotline);
$tk_zalo_qr = 'assets/images/titkul/zalo-qr.png';
$tk_zalo_qr_exists = is_file(dirname(__DIR__, 2) . '/' . $tk_zalo_qr);
?>

<section class="tk-support">
    <div class="fixwidth">
        <h2 class="tk-support-title">
            Mọi thắc mắc về phần mềm quản lý trường học,<br>
            Quý Thầy/Cô vui lòng liên hệ các kênh hỗ trợ sau
        </h2>
        <div class="tk-support-content">
            <ul class="tk-support-list">
                <li><strong><em>Cách 1:</em></strong> Liên hệ Bộ phận hỗ trợ CSKH, Hotline: <strong><a href="tel:<?= htmlspecialchars($tk_hotline_digits, ENT_QUOTES, 'UTF-8') ?>"><?= htmlspecialchars($tk_hotline, ENT_QUOTES, 'UTF-8') ?></a></strong></li>
                <li><strong><em>Cách 2:</em></strong> Nhắn tin đến bộ phận Hỗ trợ CSKH trên Zalo OA chính thức của Công ty Titkul.</li>
            </ul>
            <div class="tk-support-steps">
                <?php if ($tk_zalo_qr_exists) { ?>
                    <p>Mở Zalo OA của Titkul qua <a href="<?= htmlspecialchars($tk_zalo_link, ENT_QUOTES, 'UTF-8') ?>" target="_blank" rel="nofollow noopener">đường dẫn này</a> hoặc quét mã bằng ứng dụng Zalo.</p>
                    <div class="tk-support-qr">
                        <img src="<?= htmlspecialchars($tk_zalo_qr, ENT_QUOTES, 'UTF-8') ?>" alt="QR Zalo Titkul" loading="lazy" decoding="async" />
                    </div>
                    <p>Chọn nút “Quan tâm” và bắt đầu gửi tin nhắn để được hỗ trợ.</p>
                <?php } else { ?>
                    <a class="tk-support-zalo-link" href="<?= htmlspecialchars($tk_zalo_link, ENT_QUOTES, 'UTF-8') ?>" target="_blank" rel="nofollow noopener">
                        <i class="fab fa-comment-dots" aria-hidden="true"></i>
                        <span><strong>Mở Zalo OA TITKUL</strong><small>Nhắn tin trực tiếp với bộ phận hỗ trợ</small></span>
                        <i class="fas fa-arrow-right" aria-hidden="true"></i>
                    </a>
                <?php } ?>
            </div>
        </div>
    </div>
</section>
