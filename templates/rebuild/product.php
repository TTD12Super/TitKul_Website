<?php
$tk_product_catalog = tk_site_core_products(isset($product) && is_array($product) ? $product : array(), $lang, $sluglang);
$tk_product_specs = array(
    'website' => array(
        'title' => 'Website Quản Lý Trường Học',
        'badge' => '01 · DESKTOP WEB PLATFORM',
        'meta' => array('Trình duyệt Desktop', 'Ban Giám Hiệu · Giáo Viên · Bếp', 'Liên thông Mobile App'),
        'overview' => 'Một cổng quản trị tập trung cho toàn bộ nhịp vận hành hàng ngày',
        'description' => 'Trung tâm điều hành dành cho Ban Giám Hiệu, giáo viên và bộ phận bếp: phân tích dinh dưỡng BMI, thực đơn bán trú, sổ bé ngoan điện tử và điểm danh giáo viên – học sinh.',
        'body' => array(
            'Website Quản Lý Trường Học tập hợp các phân hệ cốt lõi vào một giao diện rõ ràng trên máy tính: từ màn hình đăng nhập phân quyền, bảng điều khiển tổng hợp chỉ số dinh dưỡng BMI, tiến độ hoàn thành sổ bé ngoan theo lớp, quản lý thực đơn bán trú cho đến nhật ký đơn xin nghỉ phép và điểm danh.',
            'Tất cả dữ liệu được cập nhật trên cùng một hệ thống giúp giảm thao tác nhập liệu lặp lại và hỗ trợ kết nối đồng bộ với các ứng dụng di động HDSchool, H2School và Zalo MiniApp.'
        ),
        'audience' => array(array('Ban Giám Hiệu', 'Theo dõi tổng quan sức khỏe, tiến độ sổ bé ngoan, nhật ký hoạt động và duyệt đơn nhanh.'), array('Giáo viên phụ trách lớp', 'Điểm danh học sinh, cập nhật sổ bé ngoan theo tháng và nắm bắt đơn xin nghỉ của lớp.'), array('Bộ phận bếp & bán trú', 'Cấu hình thực đơn hàng ngày, cân đối khẩu phần và hỗ trợ truy xuất nguồn gốc thực phẩm.')),
        'capabilities' => array(array('Dashboard tổng quan', 'Biểu đồ phân bố BMI theo khối, tiến độ nhập sổ bé ngoan từng lớp và hoạt động gần đây.'), array('Thực đơn & bán trú', 'Quản lý thực đơn hàng ngày, công cụ bếp và liên kết theo dõi khẩu phần dinh dưỡng.'), array('Sổ bé ngoan điện tử', 'Theo dõi trạng thái hoàn thành của từng lớp (Đạt / Đang nhập / Chưa nộp) trực quan.'), array('Điểm danh GV & HS', 'Tách riêng luồng điểm danh giáo viên và học sinh kèm danh sách đơn xin nghỉ phép chờ duyệt.')),
        'highlights' => array('Giao diện đăng nhập bảo mật và phân quyền theo từng vai trò trong nhà trường', 'Bảng tổng hợp phân bố BMI toàn trường và so sánh theo từng khối lớp', 'Theo dõi nhật ký thao tác mới nhất giúp minh bạch quá trình cập nhật dữ liệu', 'Danh sách sinh nhật học sinh lọc nhanh theo Tuần hoặc Tháng', 'Liên kết trực tiếp từ thẻ Đơn xin nghỉ phép sang trang duyệt đơn và điểm danh', 'Đồng bộ hai chiều với ứng dụng phụ huynh HDSchool, H2School và MiniApp'),
        'benefits' => array(array('Dễ nhìn tổng thể', 'Tất cả cảnh báo quan trọng đều xuất hiện ngay trên trang dashboard chính.'), array('Giảm việc giấy tờ', 'Thay thế tổng hợp thủ công bằng danh sách lọc và theo dõi trạng thái rõ ràng.'), array('Phối hợp liền mạch', 'Kết nối Ban Giám Hiệu, giáo viên và bộ phận bếp trên cùng luồng dữ liệu.'), array('Sẵn sàng mở rộng', 'Dễ dàng ghép nối thêm các phân hệ ứng dụng di động cho phụ huynh.')),
        'workflow' => array(array('Khảo sát & phân quyền', 'Thiết lập tài khoản cho Ban Giám Hiệu, giáo viên và bộ phận bếp.'), array('Cập nhật dữ liệu lớp', 'Nhập danh sách học sinh, thực đơn và cấu hình năm học.'), array('Tập huấn đội ngũ', 'TITKUL hướng dẫn trực tiếp từng nghiệp vụ tại phòng họp nhà trường.'), array('Vận hành & đồng bộ', 'Theo dõi tiến độ hàng ngày và kết nối thông tin tới phụ huynh.')),
        'guides' => array('Hướng dẫn đăng nhập & phân quyền tài khoản', 'Cách đọc biểu đồ phân bố BMI & tiến độ sổ bé ngoan', 'Quy trình cấu hình thực đơn & duyệt đơn xin nghỉ phép'),
        'faqs' => array(array('Website có cần cài đặt phần mềm riêng lên máy tính không?', 'Không. Cổng quản lý vận hành trực tiếp trên trình duyệt web máy tính, thuận tiện truy cập tại trường hoặc từ xa theo phân quyền.'), array('Dữ liệu trên Website có đồng bộ với ứng dụng phụ huynh không?', 'Có. Thông tin được kết nối với HDSchool, H2School hoặc MiniApp tùy gói triển khai.'), array('Nhà trường có được tập huấn trước khi sử dụng không?', 'Có. Đội ngũ TITKUL hướng dẫn các thao tác thực tế cùng nhà trường.')),
    ),
    'miniapp' => array(
        'title' => 'TITKUL Zalo MiniApp',
        'badge' => '04 · ZALO MINIAPP (ZERO INSTALL)',
        'meta' => array('Mở ngay trên Zalo', 'Không cần cài thêm app', 'Kết nối Zalo OA nhà trường'),
        'overview' => 'Tiện ích học đường ngay trong ứng dụng Zalo quen thuộc',
        'description' => 'TITKUL MiniApp giúp phụ huynh tra cứu nhanh điểm danh, thực đơn, sổ bé ngoan, thông tin sức khỏe và các cập nhật từ nhà trường ngay trong Zalo. Gia đình có thể theo dõi những thông tin cần thiết của học sinh thuận tiện mỗi ngày mà không cần cài thêm ứng dụng riêng.',
        'body' => array(
            'TITKUL MiniApp giúp phụ huynh truy cập nhanh các chức năng học đường ngay trong Zalo: Đơn nghỉ phép, Điểm danh, Sổ bé ngoan, Thực đơn, Chỉ số BMI, Biểu phí, Cân AI, Quản lý bán trú và Nhắc thuốc.',
            'Thông tin hiển thị theo trường và hồ sơ học sinh đang theo dõi, đồng bộ với hệ thống quản lý của nhà trường.'
        ),
        'audience' => array(array('Phụ huynh bận rộn', 'Mở ngay trên Zalo sẵn có, không cần tải thêm ứng dụng riêng.'), array('Nhà trường mầm non', 'Giúp phụ huynh tiếp cận thông báo thực đơn, sổ bé ngoan và điểm danh.'), array('Bộ phận chăm sóc phụ huynh', 'Kết hợp nút Quan tâm OA để gửi thông tin đồng bộ.')),
        'capabilities' => array(array('Lưới tiện ích 9 ô', 'Truy cập nhanh Đơn nghỉ phép, Điểm danh, Sổ bé ngoan, Thực đơn, Chỉ số BMI và Biểu phí.'), array('Thực đơn theo tuần', 'Phụ huynh xem trước món ăn của bé từng ngày rõ ràng, minh bạch.'), array('Sổ bé ngoan số hóa', 'Xem nhận xét và đánh giá định kỳ của cô giáo ngay trên điện thoại.'), array('Biểu đồ tăng trưởng', 'Theo dõi trực quan cân nặng, chiều cao và chỉ số BMI của trẻ.')),
        'highlights' => array('Mở trực tiếp trong Zalo, không cần tải ứng dụng từ cửa hàng', 'Hiển thị trạng thái bữa sáng và bán trú của bé trên thẻ thông tin đầu trang', 'Tích hợp nút Quan tâm OA cho kênh thông báo chính thức của nhà trường', 'Biểu tượng riêng cho nghỉ phép, thực đơn, sổ bé ngoan và nhắc thuốc', 'Xem thực đơn tuần và biểu đồ tăng trưởng ngay trong MiniApp', 'Đồng bộ với Website Quản Lý Trường Học'),
        'benefits' => array(array('Tỷ lệ sử dụng cao', 'Phụ huynh có thể mở tiện ích ngay trong Zalo đang dùng.'), array('Không tốn bộ nhớ', 'Không cần cài đặt hoặc cập nhật thêm một ứng dụng riêng.'), array('Thông tin minh bạch', 'Theo dõi trạng thái ăn sáng, bán trú, thực đơn và sức khỏe của bé.'), array('Triển khai gọn nhẹ', 'Phụ huynh quét mã QR tại trường để mở và kết nối.')),
        'workflow' => array(array('Kết nối Zalo OA', 'Liên kết MiniApp với kênh thông tin chính thức của nhà trường.'), array('Tạo mã QR truy cập', 'Đặt mã QR tại cổng trường hoặc bảng tin để phụ huynh quét mở nhanh.'), array('Phụ huynh xác nhận', 'Chọn Quan tâm OA và kết nối hồ sơ học sinh đang theo học.'), array('Tra cứu mỗi ngày', 'Xem thực đơn, điểm danh, sổ bé ngoan và biểu đồ BMI.')),
        'guides' => array('Cách quét QR mở MiniApp và bấm Quan tâm OA nhà trường', 'Hướng dẫn xem thực đơn tuần & sổ bé ngoan trên Zalo', 'Cách theo dõi biểu đồ tăng trưởng & gửi đơn nghỉ phép'),
        'faqs' => array(array('Phụ huynh có phải tải thêm ứng dụng từ cửa hàng không?', 'Không. MiniApp mở trực tiếp trong Zalo khi phụ huynh quét mã QR hoặc bấm đường dẫn từ Zalo OA của trường.'), array('MiniApp hiển thị được những tiện ích nào?', 'MiniApp hỗ trợ Đơn nghỉ phép, Điểm danh, Sổ bé ngoan, Thực đơn, Chỉ số BMI, Biểu phí, Cân AI, Quản lý bán trú và Nhắc thuốc.'), array('Dữ liệu thực đơn và sổ bé ngoan lấy từ đâu?', 'Dữ liệu được đồng bộ từ hệ thống Website Quản Lý Trường Học do nhà trường và giáo viên cập nhật.')),
    ),
);
$tk_product_meta_map = array(
    'website' => array('01 · DESKTOP WEB PLATFORM', array('Trình duyệt Desktop', 'Ban Giám Hiệu · Giáo Viên · Bếp', 'Liên thông Mobile App'), 'Một cổng quản trị tập trung cho toàn bộ nhịp vận hành hàng ngày'),
    'hdschool' => array('02 · MOBILE APP (TIỂU HỌC → THPT)', array('Ứng dụng di động', 'Phụ huynh · Học sinh · Giáo viên', 'Đồng bộ cổng quản lý'), 'Cầu nối thông tin hàng ngày giữa gia đình và nhà trường'),
    'h2school' => array('03 · MOBILE APP (MẦM NON)', array('Ứng dụng di động', 'Chuyên biệt khối Mầm non', 'Tăng trưởng · Nghỉ phép · Điểm danh'), 'Trải nghiệm ấm áp, thân thiện dành riêng cho nhà trường mầm non'),
    'miniapp' => array('04 · ZALO MINIAPP (ZERO INSTALL)', array('Mở ngay trên Zalo', 'Không cần cài thêm app', 'Kết nối Zalo OA nhà trường'), 'Tiện ích học đường ngay trong ứng dụng Zalo quen thuộc'),
);

if (!empty($row_detail['id'])) {
    $tk_product_backend_title = (string)($row_detail['ten' . $lang] ?? '');
    $tk_product_intro = tk_site_text($row_detail['mota' . $lang] ?? '');
    $tk_product_body = htmlspecialchars_decode((string)($row_detail['noidung' . $lang] ?? ''));
    $tk_product_demo_images = tk_site_demo_images($tk_product_backend_title);
    $tk_product_slug = (string)($row_detail[$sluglang] ?? '');
    foreach ($tk_product_catalog as $tk_catalog_item) {
        if (!empty($tk_catalog_item['backend']['id']) && (string)$tk_catalog_item['backend']['id'] === (string)$row_detail['id']) {
            $tk_product_key = (string)$tk_catalog_item['key'];
            $tk_product_title = (string)$tk_catalog_item['card_title'];
            break;
        }
    }
    if (empty($tk_product_key)) {
        $tk_product_identity = strtolower($tk_product_slug . ' ' . $tk_product_backend_title);
        foreach (array('h2school', 'hdschool', 'miniapp', 'website') as $tk_candidate_key) {
            $tk_candidate_title = (string)($tk_product_specs[$tk_candidate_key]['title'] ?? '');
            foreach ($tk_product_catalog as $tk_candidate_product) {
                if ((string)($tk_candidate_product['key'] ?? '') === $tk_candidate_key) {
                    $tk_candidate_title = (string)($tk_candidate_product['card_title'] ?? $tk_candidate_product['title'] ?? $tk_candidate_title);
                    break;
                }
            }
            $tk_candidate_name = strtolower($tk_candidate_title);
            if (strpos($tk_product_identity, $tk_candidate_key) !== false || ($tk_candidate_name !== '' && strpos($tk_product_identity, $tk_candidate_name) !== false)) {
                $tk_product_key = $tk_candidate_key;
                $tk_product_title = $tk_candidate_title !== '' ? $tk_candidate_title : $tk_product_backend_title;
                break;
            }
        }
    }
    if (($tk_product_key ?? '') === 'miniapp' && trim(strip_tags($tk_product_body)) === '') {
        $tk_product_intro = (string)$tk_product_specs['miniapp']['description'];
    }
    if (empty($tk_product_demo_images) && !empty($hinhanhsp) && is_array($hinhanhsp)) {
        foreach ($hinhanhsp as $image) $tk_product_demo_images[] = tk_site_image($image['photo'] ?? '', UPLOAD_PRODUCT_L, '');
    }
    if (empty($tk_product_demo_images)) $tk_product_demo_images[] = tk_site_image($row_detail['photo'] ?? '', UPLOAD_PRODUCT_L, 'assets/images/titkul/practical/school-solution-demo.png');
    $tk_product_primary_image = $tk_product_demo_images[0];
} elseif (!empty($_GET['detail']) && isset($tk_product_specs[(string)$_GET['detail']])) {
    $tk_product_key = (string)$_GET['detail'];
    $tk_product_spec = $tk_product_specs[$tk_product_key];
    $tk_catalog_item = null;
    foreach ($tk_product_catalog as $item) if ((string)$item['key'] === $tk_product_key) { $tk_catalog_item = $item; break; }
    $tk_product_title = $tk_product_spec['title'];
    $tk_product_intro = $tk_product_spec['description'];
    $tk_product_body = implode('', array_map(function ($text) { return '<p>' . tk_site_e($text) . '</p>'; }, $tk_product_spec['body']));
    $tk_product_demo_images = $tk_catalog_item['images'] ?? tk_site_demo_images($tk_product_key);
    $tk_product_primary_image = $tk_product_demo_images[0] ?? 'assets/images/titkul/practical/school-solution-demo.png';
    $row_detail = array();
    $tk_default_caps = array();
    foreach ($tk_product_spec['capabilities'] as $item) $tk_default_caps[] = array('ten' . $lang => $item[0], 'mota' . $lang => $item[1]);
    if (empty($chucnang_items)) $chucnang_items = $tk_default_caps;
    if (empty($tinhnangsp_items)) foreach ($tk_product_spec['highlights'] as $item) $tinhnangsp_items[] = array('ten' . $lang => $item);
    if (empty($loiich_items)) foreach ($tk_product_spec['benefits'] as $item) $loiich_items[] = array('ten' . $lang => $item[0], 'mota' . $lang => $item[1]);
    if (empty($hdsd_article)) foreach ($tk_product_spec['guides'] as $item) $hdsd_article[] = array('ten' . $lang => $item, $sluglang => '#pd-guides');
    $tk_product_faqs = $tk_product_spec['faqs'];
    $tk_product_workflow = $tk_product_spec['workflow'];
} else {
    $tk_products_title = !empty($title_cat) ? (string)$title_cat : (!empty($title_crumb) ? (string)$title_crumb : 'Sản phẩm');
    $tk_products_desc = !empty($mota_page) ? tk_site_text($mota_page) : '';
    $tk_products = isset($product) && is_array($product) ? $product : array();
    include __DIR__ . '/prototype-views/products.php';
    return;
}

$tk_product_title = $tk_product_title ?? (string)($row_detail['ten' . $lang] ?? '');
$tk_product_key = $tk_product_key ?? '';
[$tk_product_badge, $tk_product_meta_tags, $tk_product_overview_title] = $tk_product_meta_map[$tk_product_key] ?? array('GIẢI PHÁP TITKUL', array('Sản phẩm TITKUL'), $tk_product_title);
$tk_product_intro = $tk_product_intro !== '' ? $tk_product_intro : (string)($tk_product_specs[$tk_product_key]['description'] ?? '');
$tk_product_body = $tk_product_body ?? '';
$tk_product_faqs = $tk_product_faqs ?? array(array('Có cần cài phần mềm riêng không?', 'Tùy nền tảng: Website dùng trên trình duyệt; các ứng dụng truy cập theo hướng dẫn của TITKUL.'), array('Nhà trường được hướng dẫn sử dụng không?', 'Đội ngũ TITKUL hỗ trợ cấu hình và hướng dẫn sử dụng theo quy trình thực tế của đơn vị.'), array('Có thể trao đổi trước khi đăng ký không?', 'Nhà trường có thể gửi yêu cầu để đội ngũ TITKUL tư vấn và sắp xếp buổi giới thiệu.'));
$tk_product_workflow = $tk_product_workflow ?? array(array('Khảo sát nhu cầu', 'Trao đổi mục tiêu và quy trình hiện tại của đơn vị.'), array('Cấu hình hệ thống', 'Thiết lập thông tin, phân quyền và dữ liệu ban đầu.'), array('Tập huấn sử dụng', 'Hướng dẫn các vai trò thực hiện công việc trên hệ thống.'), array('Đồng hành vận hành', 'Tiếp nhận phản hồi trong quá trình sử dụng thực tế.'));
$tk_product_catalog = tk_site_core_products(isset($product) && is_array($product) ? $product : array(), $lang, $sluglang);
$tk_product_resource_map = array(
    'website' => array(
        array('kind' => 'pdf', 'type_label' => 'PDF · CẤP TIỂU HỌC', 'title' => 'Hướng dẫn sử dụng Website cho cấp Tiểu học', 'url' => 'https://drive.google.com/file/d/1sxVD0rt2He387DoVeGirUl55f1d69QS5/view?usp=sharing'),
        array('kind' => 'pdf', 'type_label' => 'PDF · CẤP THCS – THPT', 'title' => 'Hướng dẫn sử dụng Website cho cấp THCS – THPT', 'url' => 'https://drive.google.com/file/d/1O9hCepX8U3Yn1AFMRSMOf39dezvpR-Ej/view?usp=sharing'),
        array('kind' => 'pdf', 'type_label' => 'PDF · CẤP MẦM NON', 'title' => 'Hướng dẫn sử dụng Website cho cấp Mầm non', 'url' => 'https://drive.google.com/file/d/1I7AsGu1PPVO-XJL8cz26R4I8lM4J3apB/view?usp=sharing'),
    ),
    'miniapp' => array(
        array('kind' => 'pdf', 'type_label' => 'PDF · DÀNH CHO GIÁO VIÊN', 'title' => 'Hướng dẫn sử dụng MiniApp dành cho Giáo viên', 'url' => 'https://drive.google.com/file/d/1FX3pPAriobw-nlCSolNa7yVRO59dbDPD/view?usp=sharing'),
        array('kind' => 'pdf', 'type_label' => 'PDF · DÀNH CHO PHỤ HUYNH', 'title' => 'Hướng dẫn sử dụng MiniApp dành cho Phụ huynh', 'url' => 'https://drive.google.com/file/d/1eIxK6CDKpaxJwQgQkdaeJBqACRjfvGkK/view?usp=sharing'),
        array('kind' => 'video', 'type_label' => 'VIDEO HƯỚNG DẪN · GOOGLE DRIVE', 'title' => 'Video hướng dẫn MiniApp cho Giáo viên và Phụ huynh', 'url' => 'https://drive.google.com/file/d/1AOO1RarCxX9apXDsepRLPQIJLPSNkvxn/view?usp=sharing'),
    ),
);
$tk_product_resources = $tk_product_resource_map[$tk_product_key] ?? array();
$tk_hidden_guides = array(
    'website' => array(
        'Hướng dẫn đăng nhập & phân quyền tài khoản',
        'Cách đọc biểu đồ phân bố BMI & tiến độ sổ bé ngoan',
        'Quy trình cấu hình thực đơn & duyệt đơn xin nghỉ phép',
    ),
    'hdschool' => array(
        'ĐỐI VỚI BAN GIÁM HIỆU',
        'ĐỐI VỚI GIÁO VIÊN',
        'ĐỐI VỚI PHỤ HUYNH HỌC SINH',
        'ĐỐI VỚI HỌC SINH',
    ),
);
if (!empty($hdsd_article) && is_array($hdsd_article) && !empty($tk_hidden_guides[$tk_product_key])) {
    $tk_hidden_guide_titles = $tk_hidden_guides[$tk_product_key];
    $hdsd_article = array_values(array_filter($hdsd_article, function ($guide) use ($tk_hidden_guide_titles, $lang) {
        $guide_title = trim(strip_tags((string)($guide['ten' . $lang] ?? '')));
        return !in_array($guide_title, $tk_hidden_guide_titles, true);
    }));
}
include __DIR__ . '/prototype-views/product-detail.php';
?>
