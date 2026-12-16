<?php
/**
 * AJAX Phiếu đăng ký sử dụng dịch vụ TITKUL (mở qua mã QR — /phieu-dang-ky)
 * POST → insert #_newsletter (type = dang-ky-tu-van, hienthi = 0 → báo "mới" trong admin) → trả JSON
 */
header('Content-Type: application/json; charset=utf-8');
include "ajax_config.php";

/* --- Chỉ chấp nhận POST --- */
if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
    echo json_encode(['success' => false, 'message' => 'Method not allowed']);
    exit;
}

/* --- Honeypot chống spam bot --- */
if (isset($_POST['website']) && trim($_POST['website']) !== '') {
    echo json_encode(['success' => true, 'message' => 'Gửi phiếu đăng ký thành công!']);
    exit;
}

/* --- Helper --- */
function pdk_post($key, $max = 250)
{
    return isset($_POST[$key]) ? mb_substr(trim(htmlspecialchars($_POST[$key])), 0, $max) : '';
}

/* --- 1. Thông tin đơn vị --- */
$donvi     = pdk_post('donvi');
$daidien   = pdk_post('daidien');
$chucvu    = pdk_post('chucvu');
$diachi    = pdk_post('diachi', 500);
$dienthoai = pdk_post('dienthoai', 20);
$email     = pdk_post('email');

if ($donvi === '' || $daidien === '' || $dienthoai === '') {
    echo json_encode(['success' => false, 'message' => 'Vui lòng nhập đầy đủ tên đơn vị, họ tên người đại diện và số điện thoại.']);
    exit;
}
if (!preg_match('/^[0-9+().\s-]{8,20}$/', $dienthoai)) {
    echo json_encode(['success' => false, 'message' => 'Số điện thoại không hợp lệ.']);
    exit;
}

/* --- 2. Quy mô đơn vị --- */
$quymo = array(
    'Số lượng học sinh'           => pdk_post('soluong_hocsinh', 20),
    'Số lượng cán bộ, giáo viên'  => pdk_post('soluong_canbo', 20),
    'Số điểm/cổng cần lắp camera' => pdk_post('soluong_camera', 20),
    'Số cơ sở / chi nhánh'        => pdk_post('soluong_coso', 20)
);

/* --- 3. Dịch vụ quan tâm (whitelist) --- */
$dichvuAllow = array(
    'Hệ thống điểm danh bằng Camera AI',
    'Kiểm soát ra vào / an ninh cổng trường',
    'Quản lý học sinh, hồ sơ học tập',
    'Quản lý nhân sự, cán bộ - giáo viên',
    'Cổng thông tin điện tử nhà trường',
    'Thông báo, liên lạc phụ huynh - nhà trường',
    'Khác'
);
$dichvu = array();
if (isset($_POST['dichvu']) && is_array($_POST['dichvu'])) {
    foreach ($_POST['dichvu'] as $v) {
        $v = trim($v);
        if (in_array($v, $dichvuAllow, true)) $dichvu[] = $v;
    }
}
$dichvuKhac = pdk_post('dichvu_khac');
if (($key = array_search('Khác', $dichvu, true)) !== false) {
    $dichvu[$key] = 'Khác' . ($dichvuKhac !== '' ? ': ' . $dichvuKhac : '');
}

/* --- 4. Hình thức tư vấn (whitelist) --- */
$hinhthucAllow = array(
    'Gọi điện tư vấn',
    'Gặp trực tiếp / khảo sát tại đơn vị',
    'Demo trực tuyến',
    'Gửi báo giá qua email'
);
$hinhthuc = array();
if (isset($_POST['hinhthuc']) && is_array($_POST['hinhthuc'])) {
    foreach ($_POST['hinhthuc'] as $v) {
        $v = trim($v);
        if (in_array($v, $hinhthucAllow, true)) $hinhthuc[] = $v;
    }
}

/* --- 5. Ghi chú --- */
$ghichu = pdk_post('ghichu', 2000);

/* --- Gộp nội dung phiếu (hiển thị trong ô "Nội dung" của admin) --- */
$noidung = "[PHIẾU ĐĂNG KÝ QR]\n";
if ($chucvu !== '') $noidung .= "Chức vụ: " . $chucvu . "\n";

$quymoLines = array();
foreach ($quymo as $label => $value) {
    if ($value !== '') $quymoLines[] = $label . ": " . $value;
}
if (count($quymoLines)) $noidung .= "\n— QUY MÔ ĐƠN VỊ —\n" . implode("\n", $quymoLines) . "\n";
if (count($dichvu))     $noidung .= "\n— DỊCH VỤ QUAN TÂM —\n- " . implode("\n- ", $dichvu) . "\n";
if (count($hinhthuc))   $noidung .= "\n— HÌNH THỨC TƯ VẤN MONG MUỐN —\n- " . implode("\n- ", $hinhthuc) . "\n";
if ($ghichu !== '')     $noidung .= "\n— GHI CHÚ THÊM —\n" . $ghichu . "\n";

/* --- Insert DB --- */
$data = [
    'ten'       => $daidien,
    'dienthoai' => $dienthoai,
    'email'     => $email,
    'diachi'    => $diachi,
    'chude'     => $donvi,
    'noidung'   => $noidung,
    'type'      => 'dang-ky-tu-van',
    'ngaytao'   => time(),
    'stt'       => 1,
    'tinhtrang' => 0,
    'hienthi'   => 0 /* 0 = chưa đọc → hiển thị vào badge thông báo admin */
];

try {
    $d->insert('newsletter', $data);
} catch (Exception $e) {
    echo json_encode(['success' => false, 'message' => 'Lỗi hệ thống. Vui lòng thử lại sau.']);
    exit;
}

/* --- Gửi email admin (best-effort, không block response) --- */
try {
    require_once LIBRARIES . "class/class.Email.php";
    $emailer = new Email($d);

    if (isset($config['website']['sendmail']) && $config['website']['sendmail'] == true) {
        $emailer->setEmail('tennguoigui', $daidien);
        $emailer->setEmail('emailnguoigui', $email);
        $emailer->setEmail('dienthoainguoigui', $dienthoai);
        $emailer->setEmail('diachinguoigui', $diachi);
        $emailer->setEmail('tieudelienhe', 'Phiếu đăng ký dịch vụ TITKUL (QR)');
        $emailer->setEmail('noidunglienhe', $noidung);

        $strThongtin = '';
        if ($donvi)     $strThongtin .= 'Đơn vị: <strong>' . $donvi . '</strong><br>';
        if ($daidien)   $strThongtin .= 'Người đại diện: ' . $daidien . ($chucvu ? ' (' . $chucvu . ')' : '') . '<br>';
        if ($dienthoai) $strThongtin .= 'Tel: ' . $dienthoai . '<br>';
        if ($email)     $strThongtin .= '<a href="mailto:' . $email . '">' . $email . '</a><br>';
        if ($diachi)    $strThongtin .= 'Địa chỉ: ' . $diachi . '<br>';
        $emailer->setEmail('thongtin', $strThongtin);

        $setting = $d->rawQueryOne("select tenvi from #_setting limit 0,1");
        $subject = "Phiếu đăng ký dịch vụ mới từ " . ($setting ? $setting['tenvi'] : 'Website');
        $message = '<p>Bạn nhận được phiếu đăng ký sử dụng dịch vụ mới:</p><p>' . $strThongtin . '</p>'
                 . '<p style="white-space:pre-line">' . $noidung . '</p>';

        @$emailer->sendEmail("admin", null, $subject, $message, '');
    }
} catch (Exception $e) {
    /* Email fail → vẫn trả success vì DB đã insert */
}

echo json_encode(['success' => true, 'message' => 'Gửi phiếu đăng ký thành công! Chúng tôi sẽ liên hệ quý Thầy/Cô trong thời gian sớm nhất.']);
