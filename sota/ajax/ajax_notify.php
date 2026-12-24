<?php
/**
 * AJAX đếm thông báo mới cho trang admin (header badge tự cập nhật, không cần F5)
 * Trả JSON: { total: n, contact: n, order: n, newsletter: { "dang-ky-tu-van": n, ... } }
 */
header('Content-Type: application/json; charset=utf-8');
include "ajax_config.php";
require_once LIBRARIES . "config-type.php";

$result = array('total' => 0, 'contact' => 0, 'order' => 0, 'newsletter' => array());

/* Liên hệ chưa đọc */
$row = $d->rawQueryOne("select count(*) as num from #_contact where hienthi = 0 and type = 'contact'");
$result['contact'] = (int)$row['num'];
$result['total'] += $result['contact'];

/* Báo giá chưa đọc */
$row = $d->rawQueryOne("select count(*) as num from #_contact where hienthi = 0 and type = 'baogia'");
$result['total'] += (int)$row['num'];

/* Đăng ký (newsletter) chưa đọc theo từng type */
if (isset($config['newsletter'])) {
    foreach ($config['newsletter'] as $k => $v) {
        $row = $d->rawQueryOne("select count(*) as num from #_newsletter where type = ? and hienthi = 0", array($k));
        $result['newsletter'][$k] = (int)$row['num'];
        $result['total'] += (int)$row['num'];
    }
}

/* Đơn hàng mới */
if (isset($config['order']['active']) && $config['order']['active'] == true) {
    $row = $d->rawQueryOne("select count(*) as num from #_order where tinhtrang = 1");
    $result['order'] = (int)$row['num'];
    $result['total'] += $result['order'];
}

echo json_encode($result);
