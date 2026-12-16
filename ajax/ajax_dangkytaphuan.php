<?php
/**
 * AJAX Phiếu đăng ký tập huấn - Hướng dẫn sử dụng phần mềm TITKUL (mở qua mã QR — /dang-ky-tap-huan)
 * POST → insert #_newsletter (type = dang-ky-tap-huan, hienthi = 0 → báo "mới" trong admin) → trả JSON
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
    echo json_encode(['success' => true, 'message' => 'Gửi phiếu đăng ký tập huấn thành công!']);
    exit;
}

/* --- Helper --- */
function pth_post($key, $max = 250)
{
    return isset($_POST[$key]) ? mb_substr(trim(htmlspecialchars($_POST[$key])), 0, $max) : '';
}

/* --- 1. Thông tin đơn vị --- */
$donvi     = pth_post('donvi');
$daidien   = pth_post('daidien');
$chucvu    = pth_post('chucvu');
$diachi    = pth_post('diachi', 500);
$dienthoai = pth_post('dienthoai', 20);

if ($donvi === '' || $daidien === '' || $chucvu === '' || $dienthoai === '') {
    echo json_encode(['success' => false, 'message' => 'Vui lòng nhập đầy đủ tên đơn vị, họ tên người đại diện, chức vụ và số điện thoại.']);
    exit;
}
if (!preg_match('/^[0-9+().\s-]{8,20}$/', $dienthoai)) {
    echo json_encode(['success' => false, 'message' => 'Số điện thoại không hợp lệ.']);
    exit;
}

/* --- 2. Quy mô đơn vị --- */
$soluongHocsinh = pth_post('soluong_hocsinh', 20);
$soluongCanbo   = pth_post('soluong_canbo', 20);
if ($soluongHocsinh === '' || $soluongCanbo === '') {
    echo json_encode(['success' => false, 'message' => 'Vui lòng nhập số lượng học sinh và số lượng cán bộ, giáo viên.']);
    exit;
}

/* --- 3. Dịch vụ quan tâm (whitelist) --- */
$dichvuAllow = array(
    'Hệ thống điểm danh bằng Camera AI',
    'Kiểm soát ra vào / an ninh cổng trường',
    'Quản lý học sinh, hồ sơ học tập',
    'Quản lý nhân sự, cán bộ - giáo viên',
    'Cổng thông tin điện tử nhà trường',
    'Thông báo, liên lạc phụ huynh - nhà trường',
    'Truy xuất nguồn gốc'
);
$dichvu = array();
if (isset($_POST['dichvu']) && is_array($_POST['dichvu'])) {
    foreach ($_POST['dichvu'] as $v) {
        $v = trim($v);
        if (in_array($v, $dichvuAllow, true)) $dichvu[] = $v;
    }
}

/* --- 4. Thời gian tập huấn --- */
$thoigian = pth_post('thoigian_taphuan', 10);
if ($thoigian === '' || !preg_match('/^\d{4}-\d{2}-\d{2}$/', $thoigian)) {
    echo json_encode(['success' => false, 'message' => 'Vui lòng chọn thời gian tập huấn mong muốn.']);
    exit;
}
$thoigianText = date('d/m/Y', strtotime($thoigian));

/* --- 5. Ghi chú --- */
$ghichu = pth_post('ghichu', 2000);

/* --- Gộp nội dung phiếu (hiển thị trong ô "Nội dung" của admin) --- */
$noidung = "[PHIẾU ĐĂNG KÝ TẬP HUẤN QR]\n";
$noidung .= "Chức vụ: " . $chucvu . "\n";
$noidung .= "\n— QUY MÔ ĐƠN VỊ —\n";
$noidung .= "Số lượng học sinh: " . $soluongHocsinh . "\n";
$noidung .= "Số lượng cán bộ, giáo viên: " . $soluongCanbo . "\n";
if (count($dichvu)) $noidung .= "\n— DỊCH VỤ QUAN TÂM —\n- " . implode("\n- ", $dichvu) . "\n";
$noidung .= "\n— THỜI GIAN TẬP HUẤN MONG MUỐN —\n" . $thoigianText . "\n";
if ($ghichu !== '') $noidung .= "\n— GHI CHÚ THÊM —\n" . $ghichu . "\n";

/* --- Insert DB --- */
$data = [
    'ten'       => $daidien,
    'dienthoai' => $dienthoai,
    'email'     => '',
    'diachi'    => $diachi,
    'chude'     => $donvi,
    'noidung'   => $noidung,
    'type'      => 'dang-ky-tap-huan',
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
        $emailer->setEmail('emailnguoigui', '');
        $emailer->setEmail('dienthoainguoigui', $dienthoai);
        $emailer->setEmail('diachinguoigui', $diachi);
        $emailer->setEmail('tieudelienhe', 'Phiếu đăng ký tập huấn TITKUL (QR)');
        $emailer->setEmail('noidunglienhe', $noidung);

        $strThongtin = '';
        if ($donvi)     $strThongtin .= 'Đơn vị: <strong>' . $donvi . '</strong><br>';
        if ($daidien)   $strThongtin .= 'Người đại diện: ' . $daidien . ' (' . $chucvu . ')<br>';
        if ($dienthoai) $strThongtin .= 'Tel: ' . $dienthoai . '<br>';
        if ($diachi)    $strThongtin .= 'Địa chỉ: ' . $diachi . '<br>';
        $emailer->setEmail('thongtin', $strThongtin);

        $setting = $d->rawQueryOne("select tenvi from #_setting limit 0,1");
        $subject = "Phiếu đăng ký tập huấn mới từ " . ($setting ? $setting['tenvi'] : 'Website');
        $message = '<p>Bạn nhận được phiếu đăng ký tập huấn mới:</p><p>' . $strThongtin . '</p>'
                 . '<p style="white-space:pre-line">' . $noidung . '</p>';

        @$emailer->sendEmail("admin", null, $subject, $message, '');
    }
} catch (Exception $e) {
    /* Email fail → vẫn trả success vì DB đã insert */
}

echo json_encode(['success' => true, 'message' => 'Gửi phiếu đăng ký tập huấn thành công! Chúng tôi sẽ chủ động liên hệ để xác nhận lịch tập huấn.']);
