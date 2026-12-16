<?php
/*
 * PHIẾU ĐĂNG KÝ TẬP HUẤN - HƯỚNG DẪN SỬ DỤNG PHẦN MỀM TITKUL
 * Trang độc lập (mobile-first) — mở qua mã QR hoặc link /dang-ky-tap-huan
 * AJAX endpoint: ajax/ajax_dangkytaphuan.php → insert #_newsletter (type = dang-ky-tap-huan)
 */
if (!defined('LIBRARIES')) die("Error");

/* Favicon (nếu có) */
$pth_favicon = $d->rawQueryOne("select photo from #_photo where type = ? and act = ? limit 0,1", array('favicon', 'photo_static'));
?>
<!DOCTYPE html>
<html lang="vi">
<head>
    <meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <base href="<?= $config_base ?>" />
    <title>Phiếu đăng ký tập huấn - Hướng dẫn sử dụng phần mềm TITKUL</title>
    <meta name="description" content="Đăng ký tham gia tập huấn, hướng dẫn sử dụng và cập nhật tính năng mới của hệ thống quản trị trường học thông minh TITKUL.">
    <meta name="robots" content="noindex,follow">
    <?php if (isset($pth_favicon['photo']) && $pth_favicon['photo'] != '') { ?>
    <link href="<?= THUMBS ?>/48x48x3/<?= UPLOAD_PHOTO_L . $pth_favicon['photo'] ?>" rel="shortcut icon" type="image/x-icon" />
    <?php } ?>
    <style>
        :root {
            --pth-blue: #0a4ea3;
            --pth-blue-dark: #073a7a;
            --pth-red: #e31e24;
            --pth-ink: #03045E;
            --pth-muted: #6b7280;
            --pth-line: #d7dee8;
            --pth-bg: #eef2f7;
        }
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: "Segoe UI", Roboto, Arial, sans-serif;
            background: var(--pth-bg);
            color: var(--pth-ink);
            line-height: 1.5;
            -webkit-font-smoothing: antialiased;
        }
        .pth-page { max-width: 760px; margin: 0 auto; padding: 16px 12px 48px; }
        .pth-sheet {
            background: #fff;
            border: 1px solid var(--pth-line);
            border-radius: 12px;
            box-shadow: 0 8px 30px rgba(15, 40, 80, .08);
            padding: 28px 22px 32px;
        }
        @media (min-width: 640px) { .pth-sheet { padding: 40px 48px 44px; } }

        /* Header */
        .pth-head { text-align: center; border-bottom: 2px solid var(--pth-blue); padding-bottom: 18px; margin-bottom: 22px; }
        .pth-logo { font-size: 40px; font-weight: 800; letter-spacing: .5px; line-height: 1.1; }
        .pth-logo b { color: var(--pth-ink); }
        .pth-logo span { color: var(--pth-red); }
        .pth-slogan { font-size: 13px; letter-spacing: 1.5px; color: var(--pth-muted); text-transform: uppercase; margin-top: 4px; }
        .pth-title { font-size: 26px; font-weight: 800; margin-top: 18px; }
        .pth-subtitle { font-size: 17px; font-weight: 700; color: var(--pth-blue); text-transform: uppercase; margin-top: 2px; }
        .pth-kinhgui { font-style: italic; margin-top: 12px; font-size: 14px; }
        .pth-kinhgui b { font-style: normal; }
        .pth-intro { font-size: 14px; color: var(--pth-muted); margin-top: 6px; }

        /* Section */
        .pth-sec { margin-top: 26px; }
        .pth-sec-title {
            font-size: 16px; font-weight: 800; text-transform: uppercase; color: var(--pth-blue-dark);
            border-bottom: 2px solid var(--pth-blue); padding-bottom: 6px; margin-bottom: 14px;
        }
        .pth-sec-title em { font-style: normal; color: var(--pth-red); margin-right: 6px; }
        .pth-hint { font-size: 13px; font-style: italic; color: var(--pth-muted); margin: -6px 0 10px; }

        /* Fields */
        .pth-field { margin-bottom: 13px; }
        .pth-field label { display: block; font-size: 13.5px; font-weight: 600; margin-bottom: 4px; }
        .pth-field .req { color: var(--pth-red); }
        .pth-input, .pth-textarea {
            width: 100%; font-size: 15px; font-family: inherit; color: var(--pth-ink);
            border: 1px solid var(--pth-line); border-radius: 8px; padding: 10px 12px;
            background: #fbfcfe; transition: border-color .15s, box-shadow .15s;
        }
        .pth-input:focus, .pth-textarea:focus {
            outline: none; border-color: var(--pth-blue); box-shadow: 0 0 0 3px rgba(10, 78, 163, .12); background: #fff;
        }
        .pth-input.pth-err, .pth-textarea.pth-err { border-color: var(--pth-red); }
        .pth-errmsg { display: none; font-size: 12.5px; color: var(--pth-red); margin-top: 3px; }
        .pth-err ~ .pth-errmsg { display: block; }
        .pth-grid2 { display: grid; grid-template-columns: 1fr; gap: 0 16px; }
        @media (min-width: 560px) { .pth-grid2 { grid-template-columns: 1fr 1fr; } }

        /* Checkbox list */
        .pth-checks { display: grid; grid-template-columns: 1fr; gap: 8px; }
        .pth-check {
            display: flex; align-items: flex-start; gap: 10px; padding: 10px 12px;
            border: 1px solid var(--pth-line); border-radius: 8px; cursor: pointer; background: #fbfcfe;
            transition: border-color .15s, background .15s; font-size: 14.5px;
        }
        .pth-check:hover { border-color: var(--pth-blue); }
        .pth-check input { width: 18px; height: 18px; margin-top: 1px; accent-color: var(--pth-blue); flex: none; cursor: pointer; }
        .pth-check.pth-on { border-color: var(--pth-blue); background: #f0f6ff; }

        /* Date field */
        .pth-input[type="date"] { min-height: 44px; }

        /* Note + submit */
        .pth-privacy { font-size: 12.5px; font-style: italic; color: var(--pth-muted); margin-top: 22px; border-top: 1px dashed var(--pth-line); padding-top: 12px; }
        .pth-submit {
            display: block; width: 100%; margin-top: 18px; border: none; cursor: pointer;
            background: linear-gradient(135deg, var(--pth-blue) 0%, var(--pth-blue-dark) 100%);
            color: #fff; font-size: 16.5px; font-weight: 700; font-family: inherit;
            padding: 14px 18px; border-radius: 10px; transition: opacity .15s, transform .15s;
        }
        .pth-submit:hover { opacity: .92; }
        .pth-submit:active { transform: scale(.99); }
        .pth-submit[disabled] { opacity: .55; cursor: not-allowed; }
        .pth-msg { display: none; margin-top: 14px; padding: 12px 14px; border-radius: 8px; font-size: 14.5px; }
        .pth-msg--err { display: block; background: #fdecec; color: #a11217; border: 1px solid #f5b5b8; }

        /* Success screen */
        .pth-success { display: none; text-align: center; padding: 40px 10px 20px; }
        .pth-success-icon {
            width: 74px; height: 74px; margin: 0 auto 18px; border-radius: 50%;
            background: #e8f7ee; color: #14934a; font-size: 38px; line-height: 74px;
        }
        .pth-success h2 { font-size: 22px; margin-bottom: 8px; }
        .pth-success p { color: var(--pth-muted); font-size: 14.5px; }
        .pth-success a { color: var(--pth-blue); font-weight: 600; }

        .pth-foot { text-align: center; font-size: 12.5px; color: var(--pth-muted); margin-top: 18px; }
        .pth-hp { position: absolute; left: -9999px; top: -9999px; height: 0; overflow: hidden; }
    </style>
</head>
<body>
    <div class="pth-page">
        <div class="pth-sheet">
            <!-- Header -->
            <div class="pth-head">
                <div class="pth-logo"><b>Tit</b><span>Kul</span></div>
                <div class="pth-slogan">Giải pháp quản lý trường học thông minh</div>
                <h1 class="pth-title">PHIẾU ĐĂNG KÝ TẬP HUẤN</h1>
                <div class="pth-subtitle">Hướng dẫn sử dụng phần mềm TITKUL</div>
                <p class="pth-kinhgui"><i>Bởi:</i> <b>CÔNG TY CỔ PHẦN TITKUL</b></p>
                <p class="pth-intro">TitKul tổ chức các buổi tập huấn, hướng dẫn sử dụng và cập nhật các tính năng mới cho Quý Thầy/Cô. Quý Thầy/Cô vui lòng điền đầy đủ thông tin và đăng ký thời gian tập huấn phù hợp. Đội ngũ TitKul sẽ chủ động liên hệ để xác nhận lịch và hỗ trợ nhà trường.</p>
            </div>

            <form id="pthForm" method="post" novalidate autocomplete="on">
                <!-- Honeypot chống spam -->
                <div class="pth-hp" aria-hidden="true">
                    <label>Website<input type="text" name="website" tabindex="-1" autocomplete="off"></label>
                </div>

                <!-- 1. Thông tin đơn vị -->
                <div class="pth-sec">
                    <h2 class="pth-sec-title"><em>1.</em>Thông tin đơn vị / cá nhân đăng ký</h2>
                    <div class="pth-field">
                        <label for="pth-donvi">Tên đơn vị / Trường học <span class="req">*</span></label>
                        <input type="text" class="pth-input" id="pth-donvi" name="donvi" maxlength="250" required placeholder="VD: Trường THCS Nguyễn Du">
                        <div class="pth-errmsg">Vui lòng nhập tên đơn vị / trường học</div>
                    </div>
                    <div class="pth-grid2">
                        <div class="pth-field">
                            <label for="pth-daidien">Họ và tên người đại diện <span class="req">*</span></label>
                            <input type="text" class="pth-input" id="pth-daidien" name="daidien" maxlength="250" autocomplete="name" required placeholder="Nhập họ và tên">
                            <div class="pth-errmsg">Vui lòng nhập họ và tên người đại diện</div>
                        </div>
                        <div class="pth-field">
                            <label for="pth-chucvu">Chức vụ <span class="req">*</span></label>
                            <input type="text" class="pth-input" id="pth-chucvu" name="chucvu" maxlength="250" autocomplete="organization-title" required placeholder="VD: Hiệu trưởng">
                            <div class="pth-errmsg">Vui lòng nhập chức vụ</div>
                        </div>
                    </div>
                    <div class="pth-field">
                        <label for="pth-diachi">Địa chỉ</label>
                        <input type="text" class="pth-input" id="pth-diachi" name="diachi" maxlength="500" autocomplete="street-address" placeholder="Số nhà, đường, phường/xã, tỉnh/thành phố">
                    </div>
                    <div class="pth-field">
                        <label for="pth-dienthoai">Số điện thoại <span class="req">*</span></label>
                        <input type="tel" class="pth-input" id="pth-dienthoai" name="dienthoai" maxlength="20" autocomplete="tel" required placeholder="Nhập số điện thoại">
                        <div class="pth-errmsg">Vui lòng nhập số điện thoại hợp lệ</div>
                    </div>
                </div>

                <!-- 2. Quy mô đơn vị -->
                <div class="pth-sec">
                    <h2 class="pth-sec-title"><em>2.</em>Quy mô đơn vị</h2>
                    <div class="pth-grid2">
                        <div class="pth-field">
                            <label for="pth-hocsinh">Số lượng học sinh <span class="req">*</span></label>
                            <input type="number" min="0" class="pth-input" id="pth-hocsinh" name="soluong_hocsinh" required placeholder="VD: 1200">
                            <div class="pth-errmsg">Vui lòng nhập số lượng học sinh</div>
                        </div>
                        <div class="pth-field">
                            <label for="pth-canbo">Số lượng cán bộ, giáo viên <span class="req">*</span></label>
                            <input type="number" min="0" class="pth-input" id="pth-canbo" name="soluong_canbo" required placeholder="VD: 80">
                            <div class="pth-errmsg">Vui lòng nhập số lượng cán bộ, giáo viên</div>
                        </div>
                    </div>
                </div>

                <!-- 3. Dịch vụ quan tâm -->
                <div class="pth-sec">
                    <h2 class="pth-sec-title"><em>3.</em>Dịch vụ quan tâm</h2>
                    <p class="pth-hint">Vui lòng đánh dấu (✓) vào các dịch vụ quý đơn vị đang sử dụng / quan tâm:</p>
                    <div class="pth-checks">
                        <label class="pth-check"><input type="checkbox" name="dichvu[]" value="Hệ thống điểm danh bằng Camera AI"> Hệ thống điểm danh bằng Camera AI</label>
                        <label class="pth-check"><input type="checkbox" name="dichvu[]" value="Kiểm soát ra vào / an ninh cổng trường"> Kiểm soát ra vào / an ninh cổng trường</label>
                        <label class="pth-check"><input type="checkbox" name="dichvu[]" value="Quản lý học sinh, hồ sơ học tập"> Quản lý học sinh, hồ sơ học tập</label>
                        <label class="pth-check"><input type="checkbox" name="dichvu[]" value="Quản lý nhân sự, cán bộ - giáo viên"> Quản lý nhân sự, cán bộ - giáo viên</label>
                        <label class="pth-check"><input type="checkbox" name="dichvu[]" value="Cổng thông tin điện tử nhà trường"> Cổng thông tin điện tử nhà trường</label>
                        <label class="pth-check"><input type="checkbox" name="dichvu[]" value="Thông báo, liên lạc phụ huynh - nhà trường"> Thông báo, liên lạc phụ huynh - nhà trường</label>
                        <label class="pth-check"><input type="checkbox" name="dichvu[]" value="Truy xuất nguồn gốc"> Truy xuất nguồn gốc</label>
                    </div>
                </div>

                <!-- 4. Thời gian tập huấn -->
                <div class="pth-sec">
                    <h2 class="pth-sec-title"><em>4.</em>Thời gian tập huấn mong muốn</h2>
                    <div class="pth-field">
                        <label for="pth-thoigian">Chọn thời gian tập huấn <span class="req">*</span></label>
                        <input type="date" class="pth-input" id="pth-thoigian" name="thoigian_taphuan" required>
                        <div class="pth-errmsg">Vui lòng chọn thời gian tập huấn mong muốn</div>
                    </div>
                </div>

                <!-- 5. Ghi chú thêm -->
                <div class="pth-sec">
                    <h2 class="pth-sec-title"><em>5.</em>Ghi chú thêm</h2>
                    <div class="pth-field">
                        <textarea class="pth-textarea" name="ghichu" rows="4" maxlength="2000" placeholder="Nội dung khác quý đơn vị muốn trao đổi thêm..."></textarea>
                    </div>
                </div>

                <p class="pth-privacy">Thông tin trên do quý đơn vị/cá nhân cung cấp sẽ được TITKUL bảo mật và chỉ sử dụng cho mục đích hỗ trợ, xác nhận lịch tập huấn.</p>

                <div class="pth-msg" id="pthMsg"></div>
                <button type="submit" class="pth-submit" id="pthBtn">Gửi Phiếu Đăng Ký Tập Huấn</button>
            </form>

            <!-- Success screen -->
            <div class="pth-success" id="pthSuccess">
                <div class="pth-success-icon">✓</div>
                <h2>Gửi phiếu đăng ký tập huấn thành công!</h2>
                <p>Cảm ơn quý Thầy/Cô. Đội ngũ TITKUL sẽ chủ động liên hệ để xác nhận lịch tập huấn trong thời gian sớm nhất.</p>
                <p style="margin-top:14px;"><a href="<?= $config_base ?>">← Về trang chủ TitKul</a></p>
            </div>
        </div>
        <p class="pth-foot">Công Ty Cổ Phần TITKUL — Giải pháp quản lý trường học thông minh</p>
    </div>

    <script>
    (function () {
        var form = document.getElementById('pthForm');
        var btn = document.getElementById('pthBtn');
        var msg = document.getElementById('pthMsg');

        /* Highlight checkbox được chọn */
        form.querySelectorAll('.pth-check input[type="checkbox"]').forEach(function (cb) {
            cb.addEventListener('change', function () {
                cb.closest('.pth-check').classList.toggle('pth-on', cb.checked);
            });
        });

        function setErr(input, on) {
            input.classList.toggle('pth-err', on);
        }

        function validate() {
            var ok = true, firstErr = null;
            ['pth-donvi', 'pth-daidien', 'pth-chucvu', 'pth-hocsinh', 'pth-canbo', 'pth-thoigian'].forEach(function (id) {
                var f = document.getElementById(id);
                var bad = f.value.trim() === '';
                setErr(f, bad);
                if (bad) { ok = false; firstErr = firstErr || f; }
            });
            var phone = document.getElementById('pth-dienthoai');
            var badPhone = !/^[0-9+().\s-]{8,20}$/.test(phone.value.trim());
            setErr(phone, badPhone);
            if (badPhone) { ok = false; firstErr = firstErr || phone; }
            if (firstErr) firstErr.scrollIntoView({ behavior: 'smooth', block: 'center' });
            return ok;
        }

        /* Xóa trạng thái lỗi khi nhập lại */
        form.querySelectorAll('.pth-input').forEach(function (f) {
            f.addEventListener('input', function () { setErr(f, false); });
        });

        form.addEventListener('submit', function (e) {
            e.preventDefault();
            msg.className = 'pth-msg';
            if (!validate()) return;

            btn.disabled = true;
            btn.textContent = 'Đang gửi...';

            fetch('ajax/ajax_dangkytaphuan.php', { method: 'POST', body: new FormData(form) })
                .then(function (r) { return r.json(); })
                .then(function (data) {
                    if (data.success) {
                        form.style.display = 'none';
                        document.getElementById('pthSuccess').style.display = 'block';
                        window.scrollTo({ top: 0, behavior: 'smooth' });
                    } else {
                        msg.className = 'pth-msg pth-msg--err';
                        msg.textContent = data.message || 'Có lỗi xảy ra. Vui lòng thử lại.';
                        btn.disabled = false;
                        btn.textContent = 'Gửi Phiếu Đăng Ký Tập Huấn';
                    }
                })
                .catch(function () {
                    msg.className = 'pth-msg pth-msg--err';
                    msg.textContent = 'Lỗi kết nối. Vui lòng thử lại.';
                    btn.disabled = false;
                    btn.textContent = 'Gửi Phiếu Đăng Ký Tập Huấn';
                });
        });
    })();
    </script>
</body>
</html>
