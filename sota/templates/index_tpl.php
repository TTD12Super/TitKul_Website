<?php
if ((isset($_GET['month']) && $_GET['month'] != '') && (isset($_GET['year']) && $_GET['year'] != '')) {
    $time = $_GET['year'] . '-' . $_GET['month'] . '-1';
    $date = strtotime($time);
} else {
    $date = strtotime(date('y-m-d'));
}

$day = date('d', $date);
// $month = date('m', $date);
if(isset($_GET['month'])){
    $month = $_GET['month'];
}else{
    $month = date('m', $date);
}
$year = date('Y', $date);
$firstDay = mktime(0, 0, 0, $month, 1, $year);
$title = strftime('%B', $firstDay);
$dayOfWeek = date('D', $firstDay);
$daysInMonth = cal_days_in_month(0, $month, $year);
$timestamp = strtotime('next Sunday');
$weekDays = array();

for ($i = 0; $i < 7; $i++) {
    $weekDays[] = strftime('%a', $timestamp);
    $timestamp = strtotime('+1 day', $timestamp);
}

$blank = date('w', strtotime("{$year}-{$month}-01"));
?>
<script type="text/javascript">
$(document).ready(function() {
    $(".asd").change(function() {
        window.location.href = '<?=$config_base?>/sota/index.php?month=' + $(this).val();
    });
});
$(function() {
    $('#container').highcharts({
        chart: {
            type: 'line'
        },
        colors: ['#4681d6', '#39F', '#06C', '#036', '#000'],
        title: {
            text: 'Thống kê truy cập tháng: <?php echo $month ?> - <?php echo $year ?>'
        },
        subtitle: {
            text: ''
        },

        xAxis: {
            type: 'category',
            labels: {
                rotation: -45,
                style: {
                    fontSize: '13px',
                    fontFamily: 'Arial',

                }
            }
        },
        yAxis: {
            min: 0,
            title: {
                text: 'Số người truy cập'
            }
        },
        legend: {
            enabled: false
        },
        tooltip: {
            pointFormat: 'Tổng : <b>{point.y:.1f} Lượt truy cập</b>'
        },
        series: [{
            name: 'Population',
            data: [
                <?php for ($i = 1; $i <= $daysInMonth; $i++) :
                        $k = $i + 1;
                        $begin = strtotime($year . '-' . $month . '-' . $i);
                        $end = strtotime($year . '-' . $month . '-' . $k);
                        $todayrc = $d->rawQueryOne("select count(*) as todayrecord from #_counter where tm >= ? and tm < ?", array($begin, $end));
                        $today_visitors = $todayrc['todayrecord'];
                    ?>['<?= $i ?>', <?= $today_visitors ?>],
                <?php endfor; ?>
            ],
            dataLabels: {
                enabled: true,
                rotation: -90,
                color: '#FFFFFF',
                align: 'right',
                format: '{point.y:.1f}', // one decimal
                y: 10, // 10 pixels down from the top

                style: {
                    fontSize: '13px',
                    fontFamily: 'Arial',

                }
            }
        }]
    });
    $("#datepicker").datepicker({
        dateFormat: 'yy-mm-dd'
    });
});
</script>
<!-- Main content -->
<div class="tuyet"></div>
<div class="tuyet"></div>
<div class="tuyet"></div>
<div class="tuyet"></div>
<div class="tuyet"></div>
<div class="tuyet"></div>
<div class="tuyet"></div>
<div class="tuyet"></div>
<div class="tuyet"></div>
<div class="tuyet"></div>
<div class="">
    <!-- <div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>

<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>

<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div>
<div class="circle_admin"></div> -->
</div>
<section class="content mb-3 banner_admin" style="position: relative; overflow: hidden;">
    <div class="container-fluid">
        <h1 class="pt-3 pb-2">Chào mừng bạn đến với trang quản trị website!</h1>
        <p style="font-size: 16px;">Nếu bạn cần hỗ trợ trong quá trình sử dụng xin vui lòng</p>
        <p style="font-size: 16px;">Liên hệ với SOTA theo thông tin dưới đây: </p>
        <p style="font-size: 16px;">Điện thoại: <span style="color: yellow;">028.6279.8839</span>, Email: <span
                style="color: yellow;">info@sotagroup.vn</span></p>
    </div>
</section>
<!-- <div class="box-account-admin">
    <div class="img-box-">
        <span>
            <img src="assets/images/bg-account.png" alt="">
        </span>

    </div>
    <p>
        <strong>Administrator</strong><span>Nhà quản trị website</span>
    </p>
</div> -->
<?php
    /* ===== Khối theo dõi Đăng ký tư vấn / Liên hệ ngay trên dashboard ===== */
    $dkTypeDashboard = 'dang-ky-tu-van';
    $dkNew   = $d->rawQueryOne("select count(*) as num from #_newsletter where type = ? and hienthi = 0", array($dkTypeDashboard));
    $dkTotal = $d->rawQueryOne("select count(*) as num from #_newsletter where type = ?", array($dkTypeDashboard));
    $lhNew   = $d->rawQueryOne("select count(*) as num from #_contact where type = 'contact' and hienthi = 0");
    $dkItems = $d->rawQuery("select id, ten, dienthoai, email, chude, ngaytao, tinhtrang, hienthi from #_newsletter where type = ? order by id desc limit 8", array($dkTypeDashboard));
    $dkLinkMan  = "index.php?com=newsletter&act=man&type=" . $dkTypeDashboard;
    $dkLinkEdit = "index.php?com=newsletter&act=edit&type=" . $dkTypeDashboard;
?>
<section class="content mb-3">
    <div class="container-fluid">
        <h5 class="pt-3 pb-2 mb-0">Đăng ký tư vấn <?php if ($dkNew['num'] > 0) { ?><span class="badge badge-danger align-middle ml-1"><?=$dkNew['num']?> mới</span><?php } ?></h5>
        <div class="row">
            <!-- Thống kê nhanh -->
            <div class="col-md-4">
                <div class="row">
                    <div class="col-6">
                        <div class="small-box bg-gradient-danger">
                            <div class="inner">
                                <h3><?=$dkNew['num']?></h3>
                                <p class="mb-0">Tư vấn chưa đọc</p>
                            </div>
                            <div class="icon"><i class="fas fa-bell"></i></div>
                            <a href="<?=$dkLinkMan?>" class="small-box-footer">Xem <i class="fas fa-arrow-circle-right"></i></a>
                        </div>
                    </div>
                    <div class="col-6">
                        <div class="small-box bg-gradient-info">
                            <div class="inner">
                                <h3><?=$dkTotal['num']?></h3>
                                <p class="mb-0">Tổng đăng ký</p>
                            </div>
                            <div class="icon"><i class="fas fa-file-signature"></i></div>
                            <a href="<?=$dkLinkMan?>" class="small-box-footer">Xem <i class="fas fa-arrow-circle-right"></i></a>
                        </div>
                    </div>
                    <div class="col-6">
                        <div class="small-box bg-gradient-warning">
                            <div class="inner">
                                <h3><?=$lhNew['num']?></h3>
                                <p class="mb-0">Liên hệ chưa đọc</p>
                            </div>
                            <div class="icon"><i class="fas fa-envelope"></i></div>
                            <a href="index.php?com=contact&act=man&type=contact" class="small-box-footer">Xem <i class="fas fa-arrow-circle-right"></i></a>
                        </div>
                    </div>
                    <div class="col-6">
                        <!-- Mã QR phiếu đăng ký -->
                        <div class="card mb-3 text-center">
                            <div class="card-body p-2">
                                <img src="../qr-phieu-dang-ky.php?s=4" alt="QR phiếu đăng ký" style="width:100%;max-width:130px;">
                                <p class="mb-1 mt-1 text-sm"><b>QR phiếu đăng ký</b></p>
                                <a class="btn btn-xs btn-primary mb-1" href="../qr-phieu-dang-ky.php?s=16&download=1" title="Tải mã QR để in"><i class="fas fa-download mr-1"></i>Tải để in</a>
                                <a class="btn btn-xs btn-secondary mb-1" href="../phieu-dang-ky" target="_blank" title="Mở phiếu đăng ký"><i class="fas fa-external-link-alt mr-1"></i>Mở phiếu</a>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
            <!-- Danh sách mới nhất -->
            <div class="col-md-8">
                <div class="card card-outline card-danger mb-3">
                    <div class="card-header py-2">
                        <h3 class="card-title mt-1">Đăng ký tư vấn mới nhất</h3>
                        <div class="card-tools">
                            <a href="<?=$dkLinkMan?>" class="btn btn-tool text-primary" title="Xem tất cả">Xem tất cả <i class="fas fa-angle-right ml-1"></i></a>
                        </div>
                    </div>
                    <div class="card-body table-responsive p-0">
                        <table class="table table-hover table-sm text-sm mb-0">
                            <thead>
                                <tr>
                                    <th>Người đăng ký</th>
                                    <th>Đơn vị / Trường học</th>
                                    <th>Điện thoại</th>
                                    <th>Thời gian</th>
                                    <th>Tình trạng</th>
                                </tr>
                            </thead>
                            <tbody>
                                <?php if (empty($dkItems)) { ?>
                                    <tr><td colspan="5" class="text-center py-3">Chưa có đăng ký tư vấn nào</td></tr>
                                <?php } else { foreach ($dkItems as $dkRow) { $dkUnread = ($dkRow['hienthi'] == 0); ?>
                                    <tr class="<?=$dkUnread ? 'font-weight-bold' : ''?>" style="<?=$dkUnread ? 'background:#fff8f0;' : ''?>">
                                        <td>
                                            <a class="text-dark" href="<?=$dkLinkEdit?>&id=<?=$dkRow['id']?>" title="Xem chi tiết">
                                                <?=$dkRow['ten']?>
                                                <?php if ($dkUnread) { ?><span class="badge badge-danger ml-1">Mới</span><?php } ?>
                                            </a>
                                        </td>
                                        <td><?=$dkRow['chude']?></td>
                                        <td><a href="tel:<?=$dkRow['dienthoai']?>"><?=$dkRow['dienthoai']?></a></td>
                                        <td class="text-nowrap"><?=date("H:i d/m/Y", $dkRow['ngaytao'])?></td>
                                        <td><?php $dkStatus = $func->get_status_newsletter($dkRow['tinhtrang'], $dkTypeDashboard); echo ($dkStatus != '') ? $dkStatus : '<span class="badge badge-secondary">Chưa xử lý</span>'; ?></td>
                                    </tr>
                                <?php } } ?>
                            </tbody>
                        </table>
                    </div>
                </div>
            </div>
        </div>
    </div>
</section>

<?php
    /* ===== Khối theo dõi Đăng ký tập huấn ngay trên dashboard ===== */
    $dkthType  = 'dang-ky-tap-huan';
    $dkthNew   = $d->rawQueryOne("select count(*) as num from #_newsletter where type = ? and hienthi = 0", array($dkthType));
    $dkthTotal = $d->rawQueryOne("select count(*) as num from #_newsletter where type = ?", array($dkthType));
    $dkthItems = $d->rawQuery("select id, ten, dienthoai, email, chude, ngaytao, tinhtrang, hienthi from #_newsletter where type = ? order by id desc limit 8", array($dkthType));
    $dkthLinkMan  = "index.php?com=newsletter&act=man&type=" . $dkthType;
    $dkthLinkEdit = "index.php?com=newsletter&act=edit&type=" . $dkthType;
?>
<section class="content mb-3">
    <div class="container-fluid">
        <h5 class="pt-3 pb-2 mb-0">Đăng ký tập huấn <?php if ($dkthNew['num'] > 0) { ?><span class="badge badge-danger align-middle ml-1"><?=$dkthNew['num']?> mới</span><?php } ?></h5>
        <div class="row">
            <!-- Thống kê nhanh -->
            <div class="col-md-4">
                <div class="row">
                    <div class="col-6">
                        <div class="small-box bg-gradient-success">
                            <div class="inner">
                                <h3><?=$dkthNew['num']?></h3>
                                <p class="mb-0">Tập huấn chưa đọc</p>
                            </div>
                            <div class="icon"><i class="fas fa-chalkboard-teacher"></i></div>
                            <a href="<?=$dkthLinkMan?>" class="small-box-footer">Xem <i class="fas fa-arrow-circle-right"></i></a>
                        </div>
                    </div>
                    <div class="col-6">
                        <div class="small-box bg-gradient-info">
                            <div class="inner">
                                <h3><?=$dkthTotal['num']?></h3>
                                <p class="mb-0">Tổng đăng ký tập huấn</p>
                            </div>
                            <div class="icon"><i class="fas fa-clipboard-list"></i></div>
                            <a href="<?=$dkthLinkMan?>" class="small-box-footer">Xem <i class="fas fa-arrow-circle-right"></i></a>
                        </div>
                    </div>
                    <div class="col-6">
                        <!-- Mã QR phiếu đăng ký tập huấn -->
                        <div class="card mb-3 text-center">
                            <div class="card-body p-2">
                                <img src="../qr-dang-ky-tap-huan.php?s=4" alt="QR phiếu đăng ký tập huấn" style="width:100%;max-width:130px;">
                                <p class="mb-1 mt-1 text-sm"><b>QR phiếu tập huấn</b></p>
                                <a class="btn btn-xs btn-primary mb-1" href="../qr-dang-ky-tap-huan.php?s=16&download=1" title="Tải mã QR để in"><i class="fas fa-download mr-1"></i>Tải để in</a>
                                <a class="btn btn-xs btn-secondary mb-1" href="../dang-ky-tap-huan" target="_blank" title="Mở phiếu đăng ký tập huấn"><i class="fas fa-external-link-alt mr-1"></i>Mở phiếu</a>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
            <!-- Danh sách mới nhất -->
            <div class="col-md-8">
                <div class="card card-outline card-success mb-3">
                    <div class="card-header py-2">
                        <h3 class="card-title mt-1">Đăng ký tập huấn mới nhất</h3>
                        <div class="card-tools">
                            <a href="<?=$dkthLinkMan?>" class="btn btn-tool text-primary" title="Xem tất cả">Xem tất cả <i class="fas fa-angle-right ml-1"></i></a>
                        </div>
                    </div>
                    <div class="card-body table-responsive p-0">
                        <table class="table table-hover table-sm text-sm mb-0">
                            <thead>
                                <tr>
                                    <th>Người đăng ký</th>
                                    <th>Đơn vị / Trường học</th>
                                    <th>Điện thoại</th>
                                    <th>Thời gian</th>
                                    <th>Tình trạng</th>
                                </tr>
                            </thead>
                            <tbody>
                                <?php if (empty($dkthItems)) { ?>
                                    <tr><td colspan="5" class="text-center py-3">Chưa có đăng ký tập huấn nào</td></tr>
                                <?php } else { foreach ($dkthItems as $dkthRow) { $dkthUnread = ($dkthRow['hienthi'] == 0); ?>
                                    <tr class="<?=$dkthUnread ? 'font-weight-bold' : ''?>" style="<?=$dkthUnread ? 'background:#f0f8f0;' : ''?>">
                                        <td>
                                            <a class="text-dark" href="<?=$dkthLinkEdit?>&id=<?=$dkthRow['id']?>" title="Xem chi tiết">
                                                <?=$dkthRow['ten']?>
                                                <?php if ($dkthUnread) { ?><span class="badge badge-danger ml-1">Mới</span><?php } ?>
                                            </a>
                                        </td>
                                        <td><?=$dkthRow['chude']?></td>
                                        <td><a href="tel:<?=$dkthRow['dienthoai']?>"><?=$dkthRow['dienthoai']?></a></td>
                                        <td class="text-nowrap"><?=date("H:i d/m/Y", $dkthRow['ngaytao'])?></td>
                                        <td><?php $dkthStatus = $func->get_status_newsletter($dkthRow['tinhtrang'], $dkthType); echo ($dkthStatus != '') ? $dkthStatus : '<span class="badge badge-secondary">Chưa xử lý</span>'; ?></td>
                                    </tr>
                                <?php } } ?>
                            </tbody>
                        </table>
                    </div>
                </div>
            </div>
        </div>
    </div>
</section>

<section class="content mb-3">
    <div class="container-fluid">
        <h5 class="pt-3 pb-2">Dashboard</h5>
        <div class=" mb-2 text-sm">
            <div class="thongke">
                <?php $statistic2 = $statistic->getCounter(); ?>
                <p style="background: #FFE14C !important; color: #333 !important;"><i class="fas fa-user"></i>Đang
                    online <span><?= $statistic->getOnline() ?></span></p>
                <p style="background: #FFE14C !important; color: #333 !important;"><i
                        class="fas fa-user-friends"></i>Truy cập tuần <span><?= $statistic2['week'] ?></span></p>
                <p style="background: #FFE14C !important; color: #333 !important;"><i class="fas fa-users"></i>Truy cập
                    tháng <span><?= $statistic2['month'] ?></span></p>
                <p style="background: #FFE14C !important; color: #333 !important;"><i class="fas fa-signal"></i>Tổng
                    truy cập <span><?= $statistic2['total'] ?></span></p>
            </div>
        </div>
    </div>
</section>

<section class="content pb-4">
    <div class="container-fluid">
        <div class="card">
            <div class="card-header"
                style="background: linear-gradient(90deg, rgba(79,134,215,1) 0%, rgba(0,55,158,1) 100%);color:#fff;">
                <h5 class="mb-0">Thống kê truy cập tháng <?= $month ?>/<?= $year ?></h5>
            </div>
            <div class="card-body">
                <form class="form-filter-charts row align-items-center mb-1" action="index.php" method="get"
                    name="form-thongke" accept-charset="utf-8">
                    <select class="asd">
                        <?php for ($i = 1; $i <= date('m', $date); $i++) { ?>
                        <option value="<?= $i ?>" <?= ($month == $i) ? 'selected' : '' ?>>Tháng <?= $i ?>
                        </option>
                        <?php } ?>
                    </select>
                    <div id="container" style="width: 100%; height: 400px; margin: 0 auto"></div>
                </form>
                <div id="apexMixedChart"></div>
                <div class="thongtin d-none">
                    <p style="background: #FFE14C !important; color: #333 !important;"><i
                            class="fas fa-envelope"></i>Email <span>info@sotagroup.vn</span></p>
                    <p style="background: #FFE14C !important; color: #333 !important;"><i
                            class="fas fa-phone-volume"></i>Hotline <span>028.6279.8839</span></p>
                    <p style="background: #FFE14C !important; color: #333 !important;"><i
                            class="fab fa-facebook-messenger"></i>Zalo <span><a style="color: #333 !important;"
                                href="https://zalo.me/0902836891">0902.836.891</a></span></p>
                </div>
            </div>
        </div>
    </div>
</section>

<script src="https://code.highcharts.com/es5/highcharts.js"></script>
<script src="https://code.highcharts.com/es5/modules/exporting.js"></script>