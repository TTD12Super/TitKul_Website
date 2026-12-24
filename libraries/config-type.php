<?php
    /* Config type - Group */
    $config['group'] = array(
        /*"Group Sản Phẩm" => array(
            "product" => array("san-pham"),
            //"tags" => array("san-pham"),
            //"static" => array("gioi-thieu-san-pham"),
            //"photo" => array("slide-product"),
            //"photo_static" => array("watermark"),
            //"newsletter" => array("dangkybaogia")
        ),*/
        // "Nội dung trang chủ" => array(
        //     "photo" => array("slider"),
        //     "news" => array("feedback"),
        //     "photo_static" => array("background-tieuchi"),
        //     "tags" => array("tin-tuc"),
        //     "newsletter" => array("dangkytuyendung")
        // ),
        // "Quản lý tin tức" => array(
        //     "news" => array("tin-tuc","tin-tuc-hen-gio"),
        // ),
        "Nội dung trang chủ" => array(
            "photo"      => array("slider", "doi-tac"),
            "newsletter" => array("dang-ky-tu-van", "dang-ky-tap-huan"),
        ),
    );

    /* Config type - Product */
    require_once LIBRARIES.'type/config-type-product.php';

    /* Config type - Tags */
    //require_once LIBRARIES.'type/config-type-tags.php';

    /* Config type - Newsletter */
    require_once LIBRARIES.'type/config-type-newsletter.php';

    /* Config type - News */
    require_once LIBRARIES.'type/config-type-news.php';

    /* Config type - Static */
    require_once LIBRARIES.'type/config-type-static.php';

    /* Config type - Photo */
    require_once LIBRARIES.'type/config-type-photo.php';

    /* Seo page */
    // $config['seopage']['page'] = array(
    //     "gioi-thieu" => "Giới thiệu",
    //     "san-pham" => "Sản phẩm",
    //     "dich-vu" => "Dịch vụ",     
    //     "du-an" => "Dự án",              
    //     "tin-tuc" => "Tin tức",        
    //     "lien-he" => "Liên hệ",
        // "video" => "Video",        
        // "tim-kiem" => "Tìm kiếm"
    // );
    $config['seopage']['page'] = array(
        "gioi-thieu"       => "Giới thiệu",
        "san-pham"         => "Sản phẩm",
        "tinh-nang"        => "Tính năng nổi bật",
        "huong-dan"        => "Hướng dẫn sử dụng",
        "tin-tuc"          => "Tin tức",
        "van-ban-phap-ly"  => "Văn bản pháp lý",
        "lien-he"          => "Liên hệ",
    );
    $config['seopage']['width'] = 300;
    $config['seopage']['height'] = 200;
    $config['seopage']['thumb'] = '300x200x1';
    $config['seopage']['img_type'] = '.jpg|.gif|.png|.jpeg|.gif|.JPG|.PNG|.JPEG|.Png|.GIF';

    /* Setting */
    $config['setting']['diachi'] = true;
    $config['setting']['dienthoai'] = true;
    $config['setting']['hotline'] = true;
    $config['setting']['zalo'] = true;
    $config['setting']['oaidzalo'] = false;
    $config['setting']['copyright'] = true;
    $config['setting']['email'] = true;
    $config['setting']['website'] = false;
    $config['setting']['fanpage'] = true;      // Facebook
    $config['setting']['youtube'] = true;      // MỚI
    $config['setting']['tiktok'] = false;
    $config['setting']['toado'] = true;
    $config['setting']['slogan'] = false;
    $config['setting']['toado_iframe'] = true;
    $config['setting']['mausac'] = false;

    /* Quản lý import */
    $config['import']['images'] = false;
    $config['import']['thumb'] = '100x100x1';
    $config['import']['img_type'] = ".jpg|.gif|.png|.jpeg|.gif|.JPG|.PNG|.JPEG|.Png|.GIF";

    /* Quản lý export */
    $config['export']['category'] = false;

    /* Quản lý tài khoản */
    $config['user']['active'] = true;
    $config['user']['admin'] = false;
    $config['user']['visitor'] = false;

    /* Quản lý phân quyền */
    $config['permission'] = false;

    /* Quản lý địa điểm */
    $config['places']['active'] = false;
    $config['places']['placesship'] = false;

    /* Quản lý giỏ hàng */
    $config['order']['active'] = false;
    $config['order']['search'] = true;
    $config['order']['excel'] = true;
    $config['order']['word'] = true;
    $config['order']['excelall'] = true;
    $config['order']['wordall'] = true;
    $config['order']['thumb'] = '100x100x1';

    /* Quản lý thông báo đẩy */
    $config['onesignal'] = false;
?>