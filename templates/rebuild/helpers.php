<?php
if (!function_exists('tk_site_e')) {
    function tk_site_e($value)
    {
        return htmlspecialchars((string)$value, ENT_QUOTES, 'UTF-8');
    }
}

if (!function_exists('tk_site_text')) {
    function tk_site_text($value)
    {
        return trim(preg_replace('/\s+/u', ' ', strip_tags(htmlspecialchars_decode((string)$value))));
    }
}

if (!function_exists('tk_site_image')) {
    function tk_site_image($photo, $directory, $fallback = 'assets/images/titkul/titkul-company-logo.png')
    {
        $photo = trim((string)$photo);
        if ($photo === '') return $fallback;
        if (preg_match('~^(?:https?:)?//~i', $photo)) return $photo;
        $relative = ltrim(rtrim((string)$directory, '/') . '/' . ltrim($photo, '/'), '/');
        $project_root = dirname(__DIR__, 2);
        return is_file($project_root . '/' . $relative) ? $relative : $fallback;
    }
}

if (!function_exists('tk_site_date')) {
    function tk_site_date($timestamp)
    {
        $timestamp = (int)$timestamp;
        return $timestamp > 0 ? date('d/m/Y', $timestamp) : '';
    }
}

if (!function_exists('tk_site_pagination')) {
    function tk_site_pagination($totalItems, $perPage, $currentPage)
    {
        $totalItems = max(0, (int)$totalItems);
        $perPage = max(1, (int)$perPage);
        $totalPages = (int)ceil($totalItems / $perPage);
        if ($totalPages < 2) return '';

        $currentPage = min($totalPages, max(1, (int)$currentPage));
        $path = parse_url((string)($_SERVER['REQUEST_URI'] ?? '/'), PHP_URL_PATH);
        $path = is_string($path) && $path !== '' ? $path : '/';
        $query = $_GET;
        unset($query['p']);
        $urlFor = function ($page) use ($path, $query) {
            $nextQuery = $query;
            if ((int)$page > 1) $nextQuery['p'] = (int)$page;
            $queryString = http_build_query($nextQuery);
            return $path . ($queryString !== '' ? '?' . $queryString : '');
        };

        $start = max(1, $currentPage - 2);
        $end = min($totalPages, $currentPage + 2);
        if ($end - $start < 4) {
            if ($start === 1) $end = min($totalPages, 5);
            elseif ($end === $totalPages) $start = max(1, $totalPages - 4);
        }

        ob_start();
        ?>
        <nav class="tk-pagination" aria-label="Phân trang">
            <p class="tk-pagination__summary">Trang <strong><?= (int)$currentPage ?></strong> / <?= (int)$totalPages ?></p>
            <ul class="tk-pagination__list">
                <?php if ($currentPage > 1) { ?>
                    <li><a class="tk-pagination__step" href="<?= tk_site_e($urlFor($currentPage - 1)) ?>" rel="prev" aria-label="Trang trước">← <span>Trước</span></a></li>
                <?php } ?>
                <?php if ($start > 1) { ?>
                    <li><a class="tk-pagination__page" href="<?= tk_site_e($urlFor(1)) ?>">1</a></li>
                    <?php if ($start > 2) { ?><li class="tk-pagination__ellipsis" aria-hidden="true">…</li><?php } ?>
                <?php } ?>
                <?php for ($page = $start; $page <= $end; $page++) { ?>
                    <li><?php if ($page === $currentPage) { ?><span class="tk-pagination__page is-current" aria-current="page"><?= (int)$page ?></span><?php } else { ?><a class="tk-pagination__page" href="<?= tk_site_e($urlFor($page)) ?>"><?= (int)$page ?></a><?php } ?></li>
                <?php } ?>
                <?php if ($end < $totalPages) { ?>
                    <?php if ($end < $totalPages - 1) { ?><li class="tk-pagination__ellipsis" aria-hidden="true">…</li><?php } ?>
                    <li><a class="tk-pagination__page" href="<?= tk_site_e($urlFor($totalPages)) ?>"><?= (int)$totalPages ?></a></li>
                <?php } ?>
                <?php if ($currentPage < $totalPages) { ?>
                    <li><a class="tk-pagination__step" href="<?= tk_site_e($urlFor($currentPage + 1)) ?>" rel="next" aria-label="Trang tiếp theo"><span>Sau</span> →</a></li>
                <?php } ?>
            </ul>
        </nav>
        <?php
        return trim((string)ob_get_clean());
    }
}

if (!function_exists('tk_site_demo_images')) {
    function tk_site_demo_images($name)
    {
        $name = strtolower((string)$name);
        $image_sets = array(
            'hdschool' => array(
                'assets/images/titkul/section-4/hd-school/hd-school-01.jpeg',
                'assets/images/titkul/section-4/hd-school/hd-school-02.webp',
                'assets/images/titkul/section-4/hd-school/hd-school-03.webp',
                'assets/images/titkul/section-4/hd-school/hd-school-04.webp',
            ),
            'h2school' => array(
                'assets/images/titkul/section-4/h2school/h2school-landing-01.png',
                'assets/images/titkul/section-4/h2school/h2school-landing-02.png',
                'assets/images/titkul/section-4/h2school/h2school-landing-03.png',
                'assets/images/titkul/section-4/h2school/h2school-landing-04.png',
                'assets/images/titkul/section-4/h2school/h2school-landing-05.png',
            ),
            'miniapp' => array(
                'assets/images/titkul/section-4/miniapp/miniapp-new-01.webp',
                'assets/images/titkul/section-4/miniapp/miniapp-new-02.png',
                'assets/images/titkul/section-4/miniapp/miniapp-new-03.png',
                'assets/images/titkul/section-4/miniapp/miniapp-new-04.png',
            ),
            'website' => array(
                'assets/images/titkul/section-4/website-quan-ly-truong-hoc/website-new-03.jpeg',
            ),
        );

        if (strpos($name, 'h2school') !== false) return $image_sets['h2school'];
        if (strpos($name, 'hdschool') !== false || strpos($name, 'hd school') !== false) return $image_sets['hdschool'];
        if (strpos($name, 'miniapp') !== false || strpos($name, 'mini app') !== false) return $image_sets['miniapp'];
        if (strpos($name, 'website') !== false || strpos($name, 'web quản lý') !== false) return $image_sets['website'];
        return array();
    }
}

if (!function_exists('tk_site_core_products')) {
    /**
     * Keep backend product records as the source of names, slugs and copy while
     * supplying the four visual catalogue slots used by the approved prototype.
     */
    function tk_site_core_products($products, $lang, $sluglang)
    {
        $catalog = array(
            'website' => array(
                'title' => 'Website Quản Lý Trường Học',
                'badge' => 'Desktop Web',
                'description' => 'Cổng điều hành tổng thể dành cho Ban Giám Hiệu, giáo viên và bộ phận bếp bán trú trên trình duyệt.',
                'image_key' => 'website',
                'match' => array('website', 'web quản lý', 'web quan ly', 'cổng quản lý', 'cong quan ly'),
            ),
            'hdschool' => array(
                'title' => 'Ứng dụng HDSchool',
                'badge' => 'Mobile App',
                'description' => 'Ứng dụng di động giúp phụ huynh theo dõi điểm danh, báo bài, bảng điểm và gửi đơn nghỉ phép nhanh chóng.',
                'image_key' => 'HDSchool',
                'match' => array('hdschool'),
            ),
            'h2school' => array(
                'title' => 'Ứng dụng H2School',
                'badge' => 'Mobile App',
                'description' => 'Nền tảng thân thiện cho khối mầm non với luồng theo dõi tăng trưởng, duyệt đơn và điểm danh giáo viên.',
                'image_key' => 'H2School',
                'match' => array('h2school'),
            ),
            'miniapp' => array(
                'title' => 'TITKUL Zalo MiniApp',
                'badge' => 'Zalo MiniApp',
                'description' => 'Mở trực tiếp trên Zalo không cần cài đặt thêm ứng dụng để xem thực đơn tuần, sổ bé ngoan và chỉ số BMI.',
                'image_key' => 'MiniApp',
                'match' => array('miniapp', 'mini app', 'zalo'),
            ),
        );
        $records = array();
        $used = array();
        $products = is_array($products) ? $products : array();

        foreach ($catalog as $key => $preset) {
            $matched = null;
            foreach ($products as $index => $product) {
                if (isset($used[$index])) continue;
                $name = strtolower((string)($product['ten' . $lang] ?? ''));
                $slug = strtolower((string)($product[$sluglang] ?? ''));
                foreach ($preset['match'] as $needle) {
                    $needle = strtolower($needle);
                    if (strpos($name, $needle) !== false || strpos($slug, str_replace(' ', '-', $needle)) !== false) {
                        $matched = $product;
                        $used[$index] = true;
                        break 2;
                    }
                }
            }

            $backend_title = is_array($matched) ? trim((string)($matched['ten' . $lang] ?? '')) : '';
            $images = tk_site_demo_images($preset['image_key']);
            $records[] = array(
                'key' => $key,
                'title' => $backend_title !== '' ? $backend_title : $preset['title'],
                'card_title' => $preset['title'],
                'badge' => $preset['badge'],
                'description' => is_array($matched) && trim((string)($matched['mota' . $lang] ?? '')) !== ''
                    ? tk_site_text($matched['mota' . $lang])
                    : $preset['description'],
                'href' => is_array($matched) && !empty($matched[$sluglang]) ? (string)$matched[$sluglang] : 'san-pham?detail=' . rawurlencode($key),
                'images' => $images,
                'backend' => is_array($matched) ? $matched : array(),
            );
        }

        foreach ($products as $index => $product) {
            if (isset($used[$index])) continue;
            $title = trim((string)($product['ten' . $lang] ?? ''));
            $records[] = array(
                'key' => 'backend-' . (int)$index,
                'title' => $title,
                'card_title' => $title,
                'badge' => 'Giải pháp TITKUL',
                'description' => tk_site_text($product['mota' . $lang] ?? ''),
                'href' => !empty($product[$sluglang]) ? (string)$product[$sluglang] : 'san-pham',
                'images' => tk_site_demo_images($title),
                'backend' => $product,
            );
        }

        return $records;
    }
}
?>
