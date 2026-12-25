<?php
    $countNotify = 0;
    $contactNotify = $d->rawQuery("select id from #_contact where hienthi = 0 and type='contact' ");
    $baogiaNotify = $d->rawQuery("select id from #_contact where hienthi = 0 and type='baogia' ");
    //$dangkyNotify = $d->rawQuery("select id from #_newsletter where hienthi = 0 and type='baogia' ");
    $dangkyNotify = array();

    $countNotify += count($contactNotify) + count($dangkyNotify) + count($baogiaNotify);
    if(isset($config['newsletter']))
    {
        foreach($config['newsletter'] as $k => $v) 
        {
            $emailNotify = $d->rawQuery("select id from #_newsletter where type = ? and hienthi = 0",array($k));
            $countNotify += count($emailNotify);
        }
    }

    if(isset($config['order']['active']))
    {
        $orderNotify = $d->rawQuery("select id from #_order where tinhtrang=1");
        $countNotify += count($orderNotify);
    }
?>
<!-- Header -->
<nav class="main-header navbar navbar-expand navbar-white navbar-light text-sm">
    <!-- Left navbar links -->
    <ul class="navbar-nav">
        <li class="nav-item">
            <a class="nav-link" data-widget="pushmenu" href="#"><i class="fas fa-bars"></i></a>
        </li>
        <li class="nav-item nav-item-hello d-sm-inline-block">
            <a class="nav-link"><span class="text-split">Xin chào, <?=$_SESSION[$login_admin]['username']?>!</span></a>
        </li>
    </ul>

    <!-- Right navbar links -->
    <ul class="navbar-nav ml-auto">
        <!-- Notifications -->

        <!-- <li class="nav-item dropdown">
            <a id="dropdownSubMenu-info" href="#" data-toggle="dropdown" aria-haspopup="true" aria-expanded="false"
                class="nav-link dropdown-toggle"><i style="color: #f087001;" class="fas fa-cogs"></i> Cài đặt</a>
            <ul aria-labelledby="dropdownSubMenu-info" class="dropdown-menu dropdown-menu-right border-0 shadow">
                <?php if($config['website']['debug-developer'] && count($config['website']['lang']) >= 2) { ?>
                <li>
                    <a href="index.php?com=lang&act=man" class="dropdown-item">
                        <i class="fas fa-language"></i>
                        <span>Quản lý ngôn ngữ</span>
                    </a>
                </li>
                <div class="dropdown-divider"></div>
                <?php } ?>
                <li>
                    <a href="index.php?com=user&act=admin_edit" class="dropdown-item">
                        <i class="fas fa-user-cog"></i>
                        <span>Thông tin admin</span>
                    </a>
                </li>
                <div class="dropdown-divider"></div>
                <li>
                    <a href="index.php?com=user&act=admin_edit&changepass=1" class="dropdown-item">
                        <i class="fas fa-key"></i>
                        <span>Đổi mật khẩu</span>
                    </a>
                </li>
                <div class="dropdown-divider"></div>
                <li>
                    <a href="index.php?com=cache&act=delete" class="dropdown-item">
                        <i class="far fa-trash-alt"></i>
                        <span>Xóa bộ nhớ tạm</span>
                    </a>
                </li>
            </ul>
        </li> -->
        <li class="nav-item d-sm-inline-block">
            <a href="index.php?com=cache&amp;act=delete" class="nav-link">
                <span>Xóa cache</span>
                <i class="ml-1 far fa-trash-alt"></i>
            </a>
        </li>
        <li class="nav-item d-sm-inline-block">
            <a href="index.php?com=cache&act=sitemap" class="nav-link">Cập nhật sitemap <i
                    class="ml-1 far fa-save"></i></a>
        </li>
        <li class="nav-item d-sm-inline-block">
            <a href="../" target="_blank" class="nav-link">Xem website <i style="color: #f087001; margin-left: 0.5rem;"
                    class="fas fa-reply"></i></a>
        </li>
        <li class="nav-item dropdown">
            <a class="nav-link" data-toggle="dropdown" href="#">
                <i style="color: #f087001;" class="fas fa-bell"></i>
                <!-- Thông báo -->
                <span class="badge badge-danger" id="notifyBadgeTotal" <?=($countNotify == 0) ? 'style="display:none"' : ''?>><?=$countNotify?></span>
            </a>
            <div class="dropdown-menu dropdown-menu-right shadow">
                <span class="dropdown-item dropdown-header p-0">Thông báo</span>
                <div class="dropdown-divider"></div>
                <a href="index.php?com=contact&act=man&type=contact" class="dropdown-item"><i
                        class="fas fa-envelope mr-2"></i><span
                        class="badge badge-danger mr-1" data-notify="contact"><?=count($contactNotify)?></span> Liên hệ</a>
                <!-- <a href="index.php?com=contact&act=man&type=baogia" class="dropdown-item"><i class="fas fa-envelope mr-2"></i><span class="badge badge-danger mr-1"><?=count($baogiaNotify)?></span> BÁO GIÁ</a> -->
                <?php if(isset($config['order']['active']) && $config['order']['active']==true) { ?>
                <div class="dropdown-divider"></div>
                <a href="index.php?com=order&act=man" class="dropdown-item"><i
                        class="fas fa-shopping-bag mr-2"></i><span
                        class="badge badge-danger mr-1" data-notify="order"><?=count($orderNotify)?></span> Đơn hàng</a>
                <?php } ?>
                <?php if(isset($config['newsletter'])) { ?>
                <div class="dropdown-divider"></div>
                <?php foreach($config['newsletter'] as $k => $v) {
                        $emailNotify = $d->rawQuery("select id from #_newsletter where type = ? and hienthi = 0",array($k)); ?>
                <a href="index.php?com=newsletter&act=man&type=<?=$k?>" class="dropdown-item"><i
                        class="fas fa-mail-bulk mr-2"></i><span
                        class="badge badge-danger mr-1" data-notify-newsletter="<?=$k?>"><?=count($emailNotify)?></span> <?=$v['title_main']?></a>
                <div class="dropdown-divider"></div>
                <?php } ?>
                <?php } ?>
            </div>
        </li>
        <li class="nav-item d-sm-inline-block">
            <a href="index.php?com=user&act=logout" class="nav-link"><i style="color: #f087001;"
                    class="fas fa-sign-out-alt mr-1"></i>Đăng xuất</a>
        </li>
    </ul>
</nav>

<!-- Tự cập nhật badge thông báo (không cần tải lại trang) -->
<script>
(function () {
    var lastTotal = <?=$countNotify?>;

    function setBadge(el, num) {
        if (!el) return;
        el.textContent = num;
        el.style.display = (num > 0) ? '' : 'none';
    }

    function refreshNotify() {
        var apiBase = String(window.SOTA_API_BASE_URL || '').replace(/\/$/, '');
        fetch(apiBase + '/api/admin/notifications', { credentials: 'include', headers: { 'Accept': 'application/json' } })
        .then(function (response) { if (!response.ok) throw new Error('Không thể tải thông báo'); return response.json(); })
        .then(function (data) {
            if (!data) return;
            var badge = document.getElementById('notifyBadgeTotal');
            setBadge(badge, data.total);

            document.querySelectorAll('[data-notify="contact"]').forEach(function (el) { el.textContent = data.contact; });
            document.querySelectorAll('[data-notify="order"]').forEach(function (el) { el.textContent = data.order; });
            if (data.newsletter) {
                Object.keys(data.newsletter).forEach(function (type) {
                    document.querySelectorAll('[data-notify-newsletter="' + type + '"]').forEach(function (el) {
                        el.textContent = data.newsletter[type];
                    });
                });
            }

            /* Có thông báo mới hơn lần trước → rung chuông */
            if (data.total > lastTotal && badge) {
                var bell = badge.parentNode.querySelector('.fa-bell');
                if (bell) {
                    bell.style.animation = 'none';
                    void bell.offsetWidth;
                    bell.style.animation = 'notifyShake .8s ease';
                }
            }
            lastTotal = data.total;
        })
        .catch(function () {});
    }

    var style = document.createElement('style');
    style.textContent = '@keyframes notifyShake{0%,100%{transform:rotate(0)}20%,60%{transform:rotate(14deg)}40%,80%{transform:rotate(-14deg)}}';
    document.head.appendChild(style);

    window.sotaRefreshNotifications = refreshNotify;
    setInterval(refreshNotify, 30000);
})();
</script>
