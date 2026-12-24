<?php
/* HERO trang chủ TITKUL. Ảnh dashboard được cung cấp cho demo nội bộ.
 * Ảnh hiện chứa tên trường và dữ liệu vận hành, cần thay bằng ảnh đã ẩn thông tin
 * hoặc được phép sử dụng trước khi công khai.
 */
if (!defined('SOURCES')) die("Error");
?>
<?php if ($source == 'index') { ?>
<section class="tk-home-hero" id="tk-home-hero" aria-labelledby="tk-home-hero-title">
    <div class="tk-home-hero__glow" aria-hidden="true"></div>
    <div class="tk-home-hero__inner">
        <div class="tk-home-hero__copy">
            <h1 id="tk-home-hero-title">
                Kiến tạo giải pháp số
                <span>cho giáo dục hiện đại</span>
            </h1>
            <p class="tk-home-hero__description">
                Công ty Cổ phần Titkul là doanh nghiệp công nghệ tại TP. Hồ Chí Minh (thành lập năm 2020), chuyên về phần mềm, AI và AIoT phục vụ chuyển đổi số cho giáo dục và doanh nghiệp.
            </p>
            <p class="tk-home-hero__support">
                <span aria-hidden="true">✓</span>
                Giải pháp quản lý trường học từ mầm non đến THPT
            </p>
        </div>

        <div class="tk-home-hero__visual">
            <div class="tk-home-dashboard-frame">
                <div class="tk-home-dashboard-bar" aria-hidden="true">
                    <span class="tk-home-dashboard-dots"><i></i><i></i><i></i></span>
                </div>
                <figure class="tk-home-dashboard-image">
                    <img src="assets/images/titkul/h2school-dashboard-demo.jpg"
                        alt="Giao diện dashboard quản lý trường mầm non H2School"
                        width="2880" height="1630" fetchpriority="high" />
                </figure>
            </div>
        </div>
    </div>
</section>
<?php } ?>
