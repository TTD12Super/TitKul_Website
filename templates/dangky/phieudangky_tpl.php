<?php
/*
 * PHIẾU ĐĂNG KÝ SỬ DỤNG DỊCH VỤ PHẦN MỀM TITKUL
 * Trang độc lập (mobile-first) — mở qua mã QR hoặc link /phieu-dang-ky
 * AJAX endpoint: ajax/ajax_phieudangky.php → insert #_newsletter (type = dang-ky-tu-van)
 */
if (!defined('LIBRARIES')) die("Error");

/* Favicon (nếu có) */
$pdk_favicon = $d->rawQueryOne("select photo from #_photo where type = ? and act = ? limit 0,1", array('favicon', 'photo_static'));
?>
<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <base href="<?= $config_base ?>" />
    <title>Phiếu đăng ký sử dụng dịch vụ phần mềm TITKUL</title>
    <meta name="description" content="Phiếu đăng ký tư vấn, trải nghiệm dịch vụ phần mềm quản lý trường học thông minh TITKUL.">
    <meta name="robots" content="noindex,follow">
    <?php if (isset($pdk_favicon['photo']) && $pdk_favicon['photo'] != '') { ?>
    <link href="<?= THUMBS ?>/48x48x3/<?= UPLOAD_PHOTO_L . $pdk_favicon['photo'] ?>" rel="shortcut icon" type="image/x-icon" />
    <?php } ?>
    <style>
        :root {
            --pdk-blue: #0a4ea3;
            --pdk-blue-dark: #073a7a;
            --pdk-red: #e31e24;
            --pdk-ink: #03045E;
            --pdk-muted: #6b7280;
            --pdk-line: #d7dee8;
            --pdk-bg: #eef2f7;
        }
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: "Segoe UI", Roboto, Arial, sans-serif;
            background: var(--pdk-bg);
            color: var(--pdk-ink);
            line-height: 1.5;
            -webkit-font-smoothing: antialiased;
        }
        .pdk-page { max-width: 760px; margin: 0 auto; padding: 16px 12px 48px; }
        .pdk-sheet {
            background: #fff;
            border: 1px solid var(--pdk-line);
            border-radius: 12px;
            box-shadow: 0 8px 30px rgba(15, 40, 80, .08);
            padding: 28px 22px 32px;
        }
        @media (min-width: 640px) { .pdk-sheet { padding: 40px 48px 44px; } }

        /* Header */
        .pdk-head { text-align: center; border-bottom: 2px solid var(--pdk-blue); padding-bottom: 18px; margin-bottom: 22px; }
        .pdk-logo { font-size: 40px; font-weight: 800; letter-spacing: .5px; line-height: 1.1; }
        .pdk-logo b { color: var(--pdk-ink); }
        .pdk-logo span { color: var(--pdk-red); }
        .pdk-slogan { font-size: 13px; letter-spacing: 1.5px; color: var(--pdk-muted); text-transform: uppercase; margin-top: 4px; }
        .pdk-title { font-size: 26px; font-weight: 800; margin-top: 18px; }
        .pdk-subtitle { font-size: 17px; font-weight: 700; color: var(--pdk-blue); text-transform: uppercase; margin-top: 2px; }
        .pdk-kinhgui { font-style: italic; margin-top: 12px; font-size: 14px; }
        .pdk-kinhgui b { font-style: normal; }
        .pdk-intro { font-size: 14px; color: var(--pdk-muted); margin-top: 6px; }

        /* Section */
        .pdk-sec { margin-top: 26px; }
        .pdk-sec-title {
            font-size: 16px; font-weight: 800; text-transform: uppercase; color: var(--pdk-blue-dark);
            border-bottom: 2px solid var(--pdk-blue); padding-bottom: 6px; margin-bottom: 14px;
        }
        .pdk-sec-title em { font-style: normal; color: var(--pdk-red); margin-right: 6px; }
        .pdk-hint { font-size: 13px; font-style: italic; color: var(--pdk-muted); margin: -6px 0 10px; }

        /* Fields */
        .pdk-field { margin-bottom: 13px; }
        .pdk-field label { display: block; font-size: 13.5px; font-weight: 600; margin-bottom: 4px; }
        .pdk-field .req { color: var(--pdk-red); }
        .pdk-input, .pdk-textarea {
            width: 100%; font-size: 15px; font-family: inherit; color: var(--pdk-ink);
            border: 1px solid var(--pdk-line); border-radius: 8px; padding: 10px 12px;
            background: #fbfcfe; transition: border-color .15s, box-shadow .15s;
        }
        .pdk-input:focus, .pdk-textarea:focus {
            outline: none; border-color: var(--pdk-blue); box-shadow: 0 0 0 3px rgba(10, 78, 163, .12); background: #fff;
        }
        .pdk-input.pdk-err, .pdk-textarea.pdk-err { border-color: var(--pdk-red); }
        .pdk-errmsg { display: none; font-size: 12.5px; color: var(--pdk-red); margin-top: 3px; }
        .pdk-err ~ .pdk-errmsg { display: block; }
        .pdk-grid2 { display: grid; grid-template-columns: 1fr; gap: 0 16px; }
        @media (min-width: 560px) { .pdk-grid2 { grid-template-columns: 1fr 1fr; } }

        /* Checkbox list */
        .pdk-checks { display: grid; grid-template-columns: 1fr; gap: 8px; }
        .pdk-check {
            display: flex; align-items: flex-start; gap: 10px; padding: 10px 12px;
            border: 1px solid var(--pdk-line); border-radius: 8px; cursor: pointer; background: #fbfcfe;
            transition: border-color .15s, background .15s; font-size: 14.5px;
        }
        .pdk-check:hover { border-color: var(--pdk-blue); }
        .pdk-check input { width: 18px; height: 18px; margin-top: 1px; accent-color: var(--pdk-blue); flex: none; cursor: pointer; }
        .pdk-check.pdk-on { border-color: var(--pdk-blue); background: #f0f6ff; }
        .pdk-check-khac input[type="text"] {
            flex: 1; border: none; border-bottom: 1px dashed var(--pdk-line); background: transparent;
            font-size: 14.5px; font-family: inherit; padding: 0 2px; height: auto; width: auto; margin-top: 0;
        }
        .pdk-check-khac input[type="text"]:focus { outline: none; border-bottom-color: var(--pdk-blue); }

        /* Note + submit */
        .pdk-privacy { font-size: 12.5px; font-style: italic; color: var(--pdk-muted); margin-top: 22px; border-top: 1px dashed var(--pdk-line); padding-top: 12px; }
        .pdk-submit {
            display: block; width: 100%; margin-top: 18px; border: none; cursor: pointer;
            background: linear-gradient(135deg, var(--pdk-blue) 0%, var(--pdk-blue-dark) 100%);
            color: #fff; font-size: 16.5px; font-weight: 700; font-family: inherit;
            padding: 14px 18px; border-radius: 10px; transition: opacity .15s, transform .15s;
        }
        .pdk-submit:hover { opacity: .92; }
        .pdk-submit:active { transform: scale(.99); }
        .pdk-submit[disabled] { opacity: .55; cursor: not-allowed; }
        .pdk-msg { display: none; margin-top: 14px; padding: 12px 14px; border-radius: 8px; font-size: 14.5px; }
        .pdk-msg--err { display: block; background: #fdecec; color: #a11217; border: 1px solid #f5b5b8; }

        /* Success screen */
        .pdk-success { display: none; text-align: center; padding: 40px 10px 20px; }
        .pdk-success-icon {
            width: 74px; height: 74px; margin: 0 auto 18px; border-radius: 50%;
            background: #e8f7ee; color: #14934a; font-size: 38px; line-height: 74px;
        }
        .pdk-success h2 { font-size: 22px; margin-bottom: 8px; }
        .pdk-success p { color: var(--pdk-muted); font-size: 14.5px; }
        .pdk-success a { color: var(--pdk-blue); font-weight: 600; }

        .pdk-foot { text-align: center; font-size: 12.5px; color: var(--pdk-muted); margin-top: 18px; }
        .pdk-hp { position: absolute; left: -9999px; top: -9999px; height: 0; overflow: hidden; }
    </style>
</head>
<body>
    <div class="pdk-page">
        <div class="pdk-sheet">
            <!-- Header -->
            <div class="pdk-head">
                <div class="pdk-logo"><b>Tit</b><span>Kul</span></div>
                <div class="pdk-slogan">Giải pháp quản lý trường học thông minh</div>
                <h1 class="pdk-title">PHIẾU ĐĂNG KÝ</h1>
                <div class="pdk-subtitle">Sử dụng dịch vụ phần mềm TITKUL</div>
                <p class="pdk-kinhgui"><i>Bởi:</i> <b>CÔNG TY CỔ PHẦN TITKUL</b></p>
                <p class="pdk-intro">Đăng ký sử dụng dịch vụ sẽ được trải nghiệm <strong> miễn phí </strong> trong một học kỳ.</p>
            </div>

            <form id="pdkForm" method="post" novalidate autocomplete="on">
                <!-- Honeypot chống spam -->
                <div class="pdk-hp" aria-hidden="true">
                    <label>Website<input type="text" name="website" tabindex="-1" autocomplete="off"></label>
                </div>

                <!-- 1. Thông tin đơn vị -->
                <div class="pdk-sec">
                    <h2 class="pdk-sec-title"><em>1.</em>Thông tin đơn vị / cá nhân đăng ký</h2>
                    <div class="pdk-field">
                        <label for="pdk-donvi">Tên đơn vị / Trường học <span class="req">*</span></label>
                        <input type="text" class="pdk-input" id="pdk-donvi" name="donvi" maxlength="250" required placeholder="VD: Trường THCS Nguyễn Du">
                        <div class="pdk-errmsg">Vui lòng nhập tên đơn vị / trường học</div>
                    </div>
                    <div class="pdk-grid2">
                        <div class="pdk-field">
                            <label for="pdk-daidien">Họ và tên người đại diện <span class="req">*</span></label>
                            <input type="text" class="pdk-input" id="pdk-daidien" name="daidien" maxlength="250" autocomplete="name" required placeholder="Nhập họ và tên">
                            <div class="pdk-errmsg">Vui lòng nhập họ và tên người đại diện</div>
                        </div>
                        <div class="pdk-field">
                            <label for="pdk-chucvu">Chức vụ</label>
                            <input type="text" class="pdk-input" id="pdk-chucvu" name="chucvu" maxlength="250" autocomplete="organization-title" placeholder="VD: Hiệu trưởng">
                        </div>
                    </div>
                    <div class="pdk-field">
                        <label for="pdk-diachi">Địa chỉ</label>
                        <input type="text" class="pdk-input" id="pdk-diachi" name="diachi" maxlength="500" autocomplete="street-address" placeholder="Số nhà, đường, phường/xã, tỉnh/thành phố">
                    </div>
                    <div class="pdk-grid2">
                        <div class="pdk-field">
                            <label for="pdk-dienthoai">Số điện thoại <span class="req">*</span></label>
                            <input type="tel" class="pdk-input" id="pdk-dienthoai" name="dienthoai" maxlength="20" autocomplete="tel" required placeholder="Nhập số điện thoại">
                            <div class="pdk-errmsg">Vui lòng nhập số điện thoại hợp lệ</div>
                        </div>
                        <div class="pdk-field">
                            <label for="pdk-email">Email</label>
                            <input type="email" class="pdk-input" id="pdk-email" name="email" maxlength="250" autocomplete="email" placeholder="Nhập địa chỉ email">
                        </div>
                    </div>
                </div>

                <!-- 2. Quy mô đơn vị -->
                <div class="pdk-sec">
                    <h2 class="pdk-sec-title"><em>2.</em>Quy mô đơn vị</h2>
                    <div class="pdk-grid2">
                        <div class="pdk-field">
                            <label for="pdk-hocsinh">Số lượng học sinh</label>
                            <input type="number" min="0" class="pdk-input" id="pdk-hocsinh" name="soluong_hocsinh" placeholder="VD: 1200">
                        </div>
                        <div class="pdk-field">
                            <label for="pdk-canbo">Số lượng cán bộ, giáo viên</label>
                            <input type="number" min="0" class="pdk-input" id="pdk-canbo" name="soluong_canbo" placeholder="VD: 80">
                        </div>
                        <div class="pdk-field">
                            <label for="pdk-camera">Số điểm/cổng cần lắp camera</label>
                            <input type="number" min="0" class="pdk-input" id="pdk-camera" name="soluong_camera" placeholder="VD: 4">
                        </div>
                        <div class="pdk-field">
                            <label for="pdk-coso">Số cơ sở / chi nhánh</label>
                            <input type="number" min="0" class="pdk-input" id="pdk-coso" name="soluong_coso" placeholder="VD: 2">
                        </div>
                    </div>
                </div>

                <!-- 3. Dịch vụ quan tâm -->
                <div class="pdk-sec">
                    <h2 class="pdk-sec-title"><em>3.</em>Dịch vụ quan tâm</h2>
                    <p class="pdk-hint">Vui lòng đánh dấu (✓) vào các dịch vụ quý đơn vị quan tâm:</p>
                    <div class="pdk-checks">
                        <label class="pdk-check"><input type="checkbox" name="dichvu[]" value="Hệ thống điểm danh bằng Camera AI"> Hệ thống điểm danh bằng Camera AI</label>
                        <label class="pdk-check"><input type="checkbox" name="dichvu[]" value="Kiểm soát ra vào / an ninh cổng trường"> Kiểm soát ra vào / an ninh cổng trường</label>
                        <label class="pdk-check"><input type="checkbox" name="dichvu[]" value="Quản lý học sinh, hồ sơ học tập"> Quản lý học sinh, hồ sơ học tập</label>
                        <label class="pdk-check"><input type="checkbox" name="dichvu[]" value="Quản lý nhân sự, cán bộ - giáo viên"> Quản lý nhân sự, cán bộ - giáo viên</label>
                        <label class="pdk-check"><input type="checkbox" name="dichvu[]" value="Cổng thông tin điện tử nhà trường"> Cổng thông tin điện tử nhà trường</label>
                        <label class="pdk-check"><input type="checkbox" name="dichvu[]" value="Thông báo, liên lạc phụ huynh - nhà trường"> Thông báo, liên lạc phụ huynh - nhà trường</label>
                        <label class="pdk-check pdk-check-khac">
                            <input type="checkbox" name="dichvu[]" value="Khác" id="pdk-dichvu-khac-cb"> Khác:
                            <input type="text" name="dichvu_khac" maxlength="250" placeholder="Nhập dịch vụ khác..." id="pdk-dichvu-khac">
                        </label>
                    </div>
                </div>

                <!-- 4. Hình thức tư vấn -->
                <div class="pdk-sec">
                    <h2 class="pdk-sec-title"><em>4.</em>Hình thức tư vấn mong muốn</h2>
                    <div class="pdk-checks">
                        <label class="pdk-check"><input type="checkbox" name="hinhthuc[]" value="Gọi điện tư vấn"> Gọi điện tư vấn</label>
                        <label class="pdk-check"><input type="checkbox" name="hinhthuc[]" value="Gặp trực tiếp / khảo sát tại đơn vị"> Gặp trực tiếp / khảo sát tại đơn vị</label>
                        <label class="pdk-check"><input type="checkbox" name="hinhthuc[]" value="Demo trực tuyến"> Demo trực tuyến</label>
                        <label class="pdk-check"><input type="checkbox" name="hinhthuc[]" value="Gửi báo giá qua email"> Gửi báo giá qua email</label>
                    </div>
                </div>

                <!-- 5. Ghi chú thêm -->
                <div class="pdk-sec">
                    <h2 class="pdk-sec-title"><em>5.</em>Ghi chú thêm</h2>
                    <div class="pdk-field">
                        <textarea class="pdk-textarea" name="ghichu" rows="4" maxlength="2000" placeholder="Nội dung khác quý đơn vị muốn trao đổi thêm..."></textarea>
                    </div>
                </div>

                <p class="pdk-privacy">Thông tin trên do quý đơn vị/cá nhân cung cấp sẽ được TITKUL bảo mật và chỉ sử dụng cho mục đích tư vấn, liên hệ hỗ trợ dịch vụ.</p>

                <div class="pdk-msg" id="pdkMsg"></div>
                <button type="submit" class="pdk-submit" id="pdkBtn">Gửi Phiếu Đăng Ký</button>
            </form>

            <!-- Success screen -->
            <div class="pdk-success" id="pdkSuccess">
                <div class="pdk-success-icon">✓</div>
                <h2>Gửi phiếu đăng ký thành công!</h2>
                <p>Cảm ơn quý Thầy/Cô. Đội ngũ TITKUL sẽ liên hệ tư vấn trong thời gian sớm nhất.</p>
                <p style="margin-top:14px;"><a href="<?= $config_base ?>">← Về trang chủ TitKul</a></p>
            </div>
        </div>
        <p class="pdk-foot">Công Ty Cổ Phần TITKUL — Giải pháp quản lý trường học thông minh</p>
    </div>

    <script>
    (function () {
        var form = document.getElementById('pdkForm');
        var btn = document.getElementById('pdkBtn');
        var msg = document.getElementById('pdkMsg');

        /* Highlight checkbox được chọn */
        form.querySelectorAll('.pdk-check input[type="checkbox"]').forEach(function (cb) {
            cb.addEventListener('change', function () {
                cb.closest('.pdk-check').classList.toggle('pdk-on', cb.checked);
            });
        });

        /* Gõ vào ô "Khác" thì tự tick checkbox Khác */
        var khacText = document.getElementById('pdk-dichvu-khac');
        var khacCb = document.getElementById('pdk-dichvu-khac-cb');
        khacText.addEventListener('input', function () {
            if (khacText.value.trim() !== '' && !khacCb.checked) {
                khacCb.checked = true;
                khacCb.dispatchEvent(new Event('change'));
            }
        });
        /* Click vào ô text không toggle checkbox */
        khacText.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); khacText.focus(); });

        function setErr(input, on) {
            input.classList.toggle('pdk-err', on);
        }

        function validate() {
            var ok = true, firstErr = null;
            ['pdk-donvi', 'pdk-daidien'].forEach(function (id) {
                var f = document.getElementById(id);
                var bad = f.value.trim() === '';
                setErr(f, bad);
                if (bad) { ok = false; firstErr = firstErr || f; }
            });
            var phone = document.getElementById('pdk-dienthoai');
            var badPhone = !/^[0-9+().\s-]{8,20}$/.test(phone.value.trim());
            setErr(phone, badPhone);
            if (badPhone) { ok = false; firstErr = firstErr || phone; }
            if (firstErr) firstErr.scrollIntoView({ behavior: 'smooth', block: 'center' });
            return ok;
        }

        /* Xóa trạng thái lỗi khi nhập lại */
        form.querySelectorAll('.pdk-input').forEach(function (f) {
            f.addEventListener('input', function () { setErr(f, false); });
        });

        form.addEventListener('submit', function (e) {
            e.preventDefault();
            msg.className = 'pdk-msg';
            if (!validate()) return;

            btn.disabled = true;
            btn.textContent = 'Đang gửi...';

            fetch('ajax/ajax_phieudangky.php', { method: 'POST', body: new FormData(form) })
                .then(function (r) { return r.json(); })
                .then(function (data) {
                    if (data.success) {
                        form.style.display = 'none';
                        document.getElementById('pdkSuccess').style.display = 'block';
                        window.scrollTo({ top: 0, behavior: 'smooth' });
                    } else {
                        msg.className = 'pdk-msg pdk-msg--err';
                        msg.textContent = data.message || 'Có lỗi xảy ra. Vui lòng thử lại.';
                        btn.disabled = false;
                        btn.textContent = 'Gửi Phiếu Đăng Ký';
                    }
                })
                .catch(function () {
                    msg.className = 'pdk-msg pdk-msg--err';
                    msg.textContent = 'Lỗi kết nối. Vui lòng thử lại.';
                    btn.disabled = false;
                    btn.textContent = 'Gửi Phiếu Đăng Ký';
                });
        });
    })();
    </script>
</body>
</html>
