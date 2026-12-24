<section data-view="product-detail" class="bg-white">
      <!-- 1. HERO -->
      <div class="relative overflow-hidden bg-white tk-grid-light border-b border-tk-line py-14 lg:py-20">
        <div class="absolute -right-24 -top-24 w-96 h-96 rounded-full border border-dashed border-tk-blue/18 tk-spin-slow pointer-events-none"></div>
        <div class="relative z-10 max-w-7xl mx-auto px-6">
          <div class="flex flex-wrap items-center justify-between gap-4 mb-10">
            <a href="#products" data-view-link="products" class="text-sm font-bold text-tk-blue hover:text-tk-red transition">← Tất cả sản phẩm</a>
            <div class="flex flex-wrap gap-2" id="detailProductTabs" role="navigation" aria-label="Chọn sản phẩm">
              <span class="px-4 py-1.5 rounded-full text-xs font-bold bg-tk-blue text-white"><?= tk_site_e($tk_product_title) ?></span>
              <?php foreach (($tk_product_catalog ?? array()) as $tk_related_tab) { if ((string)$tk_related_tab['key'] === (string)$tk_product_key) continue; $tk_tab_name = (string)$tk_related_tab['title']; $tk_tab_href = (string)$tk_related_tab['href']; ?>
                <a href="<?= tk_site_e($tk_tab_href) ?>" class="px-4 py-1.5 rounded-full text-xs font-bold bg-tk-mist text-tk-navy border border-tk-line hover:border-tk-blue transition"><?= tk_site_e($tk_tab_name) ?></a>
              <?php } ?>
            </div>
          </div>

          <div class="grid lg:grid-cols-12 gap-12 items-center">
            <div class="lg:col-span-6 space-y-5">
              <span id="detailBadge" class="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-tk-blue-soft text-tk-blue text-[11px] font-bold uppercase tracking-[0.14em]"><?= tk_site_e($tk_product_badge ?? 'GIẢI PHÁP TITKUL') ?></span>
              <h1 id="detailTitle" class="tk-hero-title text-4xl sm:text-5xl lg:text-[52px] font-extrabold text-tk-navy leading-[1.08] tracking-tight"><?= tk_site_e($tk_product_title) ?></h1>
              <p id="detailDesc" class="text-tk-muted text-base sm:text-lg leading-relaxed"><?= tk_site_e($tk_product_intro) ?></p>
              <div id="detailMetaTags" data-detail-product="<?= tk_site_e($tk_product_key) ?>" class="flex flex-wrap gap-2 pt-1"><?php foreach (($tk_product_meta_tags ?? array('Sản phẩm TITKUL')) as $tk_meta_tag) { ?><span class="px-3 py-1 rounded-full bg-white border border-tk-line text-xs font-semibold text-tk-navy"><?= tk_site_e($tk_meta_tag) ?></span><?php } ?><?php if (!empty($row_detail['masp'])) { ?><span class="px-3 py-1 rounded-full bg-white border border-tk-line text-xs font-semibold text-tk-navy"><?= tk_site_e($row_detail['masp']) ?></span><?php } ?></div>
              <div class="flex flex-wrap items-center gap-3 pt-2">
                <a href="#contact" data-view-link="contact" class="px-7 py-3.5 rounded-full bg-tk-blue hover:bg-tk-blue-dark text-white font-bold text-sm shadow-[0_10px_26px_rgba(18,103,204,0.22)] transition hover:-translate-y-0.5">Đăng ký tư vấn &amp; demo ↗</a>
                <a href="#pd-gallery" class="px-6 py-3.5 rounded-full bg-white border border-tk-line hover:border-tk-blue text-tk-navy font-bold text-sm transition">Xem giao diện thực tế ↓</a>
              </div>
            </div>
            <div id="detailHeroMedia" class="lg:col-span-6 flex justify-center">
              <?php if (stripos($tk_product_title, 'website') !== false || stripos($tk_product_title, 'quản lý') !== false) { ?>
              <div class="tk-beam-card w-full max-w-[540px] shadow-[0_24px_60px_rgba(7,27,67,0.12)]"><div class="rounded-[18px] overflow-hidden bg-white p-2"><div class="px-3 py-1.5 mb-2 bg-tk-mist rounded-lg flex items-center gap-1.5"><span class="w-2 h-2 rounded-full bg-tk-red"></span><span class="w-2 h-2 rounded-full bg-amber-400"></span><span class="w-2 h-2 rounded-full bg-emerald-400"></span><span class="ml-2 text-[10px] font-semibold text-tk-muted"><?= tk_site_e($tk_product_title) ?></span></div><img src="<?= tk_site_e($tk_product_primary_image) ?>" alt="<?= tk_site_e($tk_product_title) ?>" class="w-full h-[270px] object-cover object-top rounded-xl"></div></div>
              <?php } else { ?><div class="flex items-center justify-center gap-4"><div class="p-1.5 rounded-[26px] bg-white border border-tk-line shadow-xl -rotate-3 hover:rotate-0 transition-transform duration-500"><img src="<?= tk_site_e($tk_product_primary_image) ?>" alt="<?= tk_site_e($tk_product_title) ?>" class="h-[310px] w-auto rounded-[20px]"></div><?php if (!empty($tk_product_demo_images[1])) { ?><div class="p-1.5 rounded-[26px] bg-white border border-tk-line shadow-xl rotate-3 hover:rotate-0 transition-transform duration-500 hidden sm:block"><img src="<?= tk_site_e($tk_product_demo_images[1]) ?>" alt="<?= tk_site_e($tk_product_title) ?>" class="h-[280px] w-auto rounded-[20px]"></div><?php } ?></div><?php } ?>
            </div>
          </div>
        </div>
      </div>

      <!-- 3. OVERVIEW & TARGET AUDIENCE ($row_detail['noidung'.$lang]) -->
      <div id="pd-overview" class="max-w-7xl mx-auto px-6 py-20 grid lg:grid-cols-12 gap-12 items-start">
        <div class="lg:col-span-7 space-y-5">
          <p class="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue flex items-center gap-2"><span class="w-5 h-[2px] bg-tk-red"></span>Giới Thiệu Sản Phẩm</p>
          <h2 id="detailOverviewTitle" class="tk-sec-title text-3xl sm:text-4xl font-extrabold text-tk-navy leading-tight"><?= tk_site_e($tk_product_overview_title ?? $tk_product_title) ?></h2>
          <?php if ($tk_product_body !== '') { ?><div id="detailOverviewText" class="rich-content text-tk-muted text-base leading-relaxed"><?= $tk_product_body ?></div><?php } else { ?><p id="detailOverviewText" class="text-tk-muted text-base leading-relaxed"><?= tk_site_e($tk_product_intro) ?></p><?php } ?>
          <?php if (!empty($row_detail['masp']) && $tk_product_key !== 'h2school') { ?><p id="detailOverviewSub" class="text-tk-muted text-sm leading-relaxed">Mã sản phẩm: <?= tk_site_e($row_detail['masp']) ?></p><?php } ?>
        </div>
        <div class="lg:col-span-5 rounded-3xl bg-tk-mist border border-tk-line p-7 space-y-4">
          <span class="text-[11px] font-bold uppercase tracking-[0.14em] text-tk-red">Phù hợp dành cho</span>
          <div id="detailAudience" class="space-y-3">
            <?php
            $tk_audience_map = array(
                'website' => array(array('Ban Giám Hiệu', 'Theo dõi hoạt động và tiến độ toàn trường.'), array('Giáo viên', 'Cập nhật công việc chuyên môn và thông tin lớp học.'), array('Bộ phận bán trú', 'Phối hợp thực đơn và các tác vụ bán trú.')),
                'hdschool' => array(array('Phụ huynh', 'Tra cứu điểm danh, kết quả học tập, thông báo và hoạt động của con.'), array('Học sinh', 'Xem điểm, thời khóa biểu, bài tập và thông tin học tập từ nhà trường.'), array('Gia đình học sinh', 'Theo dõi các cập nhật học tập và thông tin từ nhà trường thuận tiện trên ứng dụng.')),
                'h2school' => array(array('Phụ huynh', 'Tra cứu điểm danh, thực đơn, sổ bé ngoan và thông tin sinh hoạt của học sinh.'), array('Học sinh', 'Theo dõi các thông tin hằng ngày được nhà trường chia sẻ phù hợp với lứa tuổi.'), array('Gia đình học sinh', 'Nắm bắt cập nhật về hoạt động, dinh dưỡng và việc chăm sóc bé tại trường.')),
                'miniapp' => array(array('Phụ huynh', 'Tra cứu điểm danh, thực đơn, sổ bé ngoan và thông tin của học sinh ngay trên Zalo.'), array('Gia đình', 'Theo dõi các cập nhật về hoạt động, dinh dưỡng và sức khỏe của bé.'), array('Người chăm sóc', 'Mở nhanh thông tin cần thiết mà không phải cài thêm một ứng dụng riêng.')),
            );
            foreach (($tk_audience_map[$tk_product_key] ?? $tk_audience_map['website']) as $tk_audience_index => $tk_audience_item) { ?>
              <div class="p-4 rounded-2xl bg-white border border-tk-line flex gap-3.5 items-start"><span class="w-8 h-8 shrink-0 rounded-full <?= $tk_audience_index % 2 === 0 ? 'bg-tk-blue-soft text-tk-blue' : 'bg-tk-red-soft text-tk-red' ?> font-extrabold text-xs grid place-items-center"><?= str_pad((string)($tk_audience_index + 1), 2, '0', STR_PAD_LEFT) ?></span><div><h3 class="text-sm font-extrabold text-tk-navy"><?= tk_site_e($tk_audience_item[0]) ?></h3><p class="text-xs text-tk-muted mt-0.5 leading-relaxed"><?= tk_site_e($tk_audience_item[1]) ?></p></div></div>
            <?php } ?>
          </div>
        </div>
      </div>

      <!-- 4. CORE CAPABILITIES ($chucnang_items) -->
      <?php if (!in_array($tk_product_key, array('hdschool', 'h2school', 'miniapp'), true)) { ?>
      <div id="pd-capabilities" class="bg-tk-mist border-y border-tk-line py-20">
        <div class="max-w-7xl mx-auto px-6">
          <div class="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-12">
            <div>
              <p class="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue mb-2 flex items-center gap-2"><span class="w-5 h-[2px] bg-tk-blue"></span>Các Chức Năng Chính</p>
              <h2 class="tk-sec-title text-3xl sm:text-4xl font-extrabold text-tk-navy">Hỗ trợ công việc trong từng bước</h2>
            </div>
            <span class="text-xs font-semibold text-tk-muted"><?= count($chucnang_items ?? array()) ?> hạng mục</span>
          </div>
          <div id="detailCapabilities" class="grid sm:grid-cols-2 lg:grid-cols-4 gap-5">
            <?php foreach (($chucnang_items ?? array()) as $index => $item) { $item_title = (string)($item['ten' . $lang] ?? ''); $item_desc = tk_site_text($item['mota' . $lang] ?? ''); $item_img = tk_site_image($item['photo'] ?? '', UPLOAD_PHOTO_L, ''); ?>
            <article class="group p-6 rounded-2xl bg-white border border-tk-line hover:border-tk-blue/50 hover:shadow-lg transition-all hover:-translate-y-1 flex flex-col"><div class="flex items-center justify-between mb-4"><span class="w-11 h-11 rounded-xl <?= $index % 2 === 0 ? 'bg-tk-blue-soft text-tk-blue' : 'bg-tk-red-soft text-tk-red' ?> grid place-items-center text-xl"><?php if ($item_img !== '') { ?><img src="<?= tk_site_e($item_img) ?>" alt="" class="w-7 h-7 object-contain"><?php } else { ?>✦<?php } ?></span><span class="text-[11px] font-bold text-slate-400"><?= str_pad((string)($index + 1), 2, '0', STR_PAD_LEFT) ?></span></div><h3 class="text-base font-extrabold text-tk-navy mb-2"><?= tk_site_e($item_title) ?></h3><?php if ($item_desc !== '') { ?><p class="text-xs text-tk-muted leading-relaxed"><?= tk_site_e($item_desc) ?></p><?php } ?></article>
            <?php } ?>
          </div>
        </div>
      </div>

      <?php } ?>

      <!-- 5. PRODUCT SCREEN GALLERY ($hinhanhsp / tk_site_demo_images) -->
      <div id="pd-gallery" class="max-w-7xl mx-auto px-6 py-20">
        <div class="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-10">
          <div>
            <p class="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-red mb-2 flex items-center gap-2"><span class="w-5 h-[2px] bg-tk-red"></span>Giao Diện Thực Tế</p>
            <h2 class="tk-sec-title text-3xl sm:text-4xl font-extrabold text-tk-navy">Một trải nghiệm rõ ràng, liền mạch</h2>
          </div>
          <span class="text-xs font-semibold text-tk-muted">Bấm vào từng ảnh để phóng to</span>
        </div>
        <div id="detailGallery" class="grid sm:grid-cols-2 lg:grid-cols-3 gap-6">
          <?php
          $tk_website_gallery_captions = array('Giao diện Website 01');
          foreach ($tk_product_demo_images as $index => $image) {
              $tk_gallery_caption = $tk_product_key === 'website' ? ($tk_website_gallery_captions[$index] ?? 'Giao diện Website Quản Lý Trường Học') : $tk_product_title;
          ?>
          <figure data-lightbox="<?= tk_site_e($image) ?>" data-caption="<?= tk_site_e($tk_gallery_caption) ?>" class="tk-reveal cursor-zoom-in rounded-2xl border border-tk-line bg-white overflow-hidden shadow-sm hover:shadow-xl transition group"><div class="h-[300px] bg-tk-mist p-3 flex items-center justify-center overflow-hidden"><img src="<?= tk_site_e($image) ?>" alt="<?= tk_site_e($tk_gallery_caption) ?>" class="h-full max-w-full object-contain rounded-xl group-hover:scale-[1.03] transition-transform duration-500" loading="lazy"></div><figcaption class="px-4 py-3 text-sm font-bold text-tk-navy"><?= tk_site_e($tk_gallery_caption) ?><?php if ($tk_product_key !== 'website') { ?> <span class="text-tk-muted font-medium">/ <?= str_pad((string)($index + 1), 2, '0', STR_PAD_LEFT) ?></span><?php } ?></figcaption></figure><?php } ?>
        </div>
      </div>

      <!-- 6. HIGHLIGHTS ($tinhnangsp_items) -->
      <?php if (!in_array($tk_product_key, array('hdschool', 'h2school', 'miniapp'), true)) { ?>
      <div id="pd-highlights" class="bg-white border-t border-tk-line py-20">
        <div class="max-w-7xl mx-auto px-6">
          <div class="max-w-2xl mb-12">
            <p class="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue mb-2 flex items-center gap-2"><span class="w-5 h-[2px] bg-tk-blue"></span>Tính Năng Nổi Bật</p>
            <h2 id="detailHighlightHeading" class="tk-sec-title text-3xl sm:text-4xl font-extrabold text-tk-navy">Những điểm nổi bật của <?= tk_site_e($tk_product_title) ?></h2>
          </div>
          <div id="detailHighlights" class="grid md:grid-cols-2 gap-x-12 border-t border-tk-line">
            <?php foreach (($tinhnangsp_items ?? array()) as $index => $item) { ?><article class="flex gap-4 border-b border-tk-line py-5"><span class="text-sm font-extrabold text-tk-red"><?= str_pad((string)($index + 1), 2, '0', STR_PAD_LEFT) ?></span><div><?php if (!empty($item['photo'])) { ?><img src="<?= tk_site_e(UPLOAD_PHOTO_L . $item['photo']) ?>" alt="" class="mb-3 h-16 w-16 rounded-xl object-cover" loading="lazy"><?php } ?><h3 class="font-bold text-tk-navy"><?= tk_site_e($item['ten' . $lang] ?? '') ?></h3></div></article><?php } ?>
          </div>
        </div>
      </div>

      <?php } ?>

      <!-- 7. BENEFITS ($loiich_items) -->
      <div id="pd-benefits" class="bg-tk-mist border-y border-tk-line py-20">
        <div class="max-w-7xl mx-auto px-6 grid lg:grid-cols-12 gap-12 items-center">
          <div class="lg:col-span-6 space-y-6">
            <div>
              <p class="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-red mb-2 flex items-center gap-2"><span class="w-5 h-[2px] bg-tk-red"></span>Giá Trị Mang Lại</p>
              <h2 class="tk-sec-title text-3xl sm:text-4xl font-extrabold text-tk-navy leading-tight">Hỗ trợ nhà trường tập trung vào điều cốt lõi</h2>
            </div>
            <div id="detailBenefits" class="grid sm:grid-cols-2 gap-4"><?php $tk_benefit_count = count($loiich_items ?? array()); foreach (($loiich_items ?? array()) as $index => $item) { ?><article class="p-4 rounded-2xl bg-white border border-tk-line<?= $tk_benefit_count === 3 && $index === 2 ? ' sm:col-span-2' : '' ?>"><span class="text-xs font-extrabold text-tk-blue"><?= str_pad((string)($index + 1), 2, '0', STR_PAD_LEFT) ?></span><h3 class="mt-2 text-sm font-extrabold text-tk-navy"><?= tk_site_e($item['ten' . $lang] ?? '') ?></h3><?php if (!empty($item['mota' . $lang])) { ?><p class="mt-1 text-xs leading-relaxed text-tk-muted"><?= tk_site_e(tk_site_text($item['mota' . $lang])) ?></p><?php } ?></article><?php } ?></div>
          </div>
          <div id="detailBenefitMedia" class="lg:col-span-6 flex justify-center"><div class="tk-beam-card w-full max-w-[500px]"><img src="<?= tk_site_e($tk_product_primary_image) ?>" alt="<?= tk_site_e($tk_product_title) ?>" class="w-full h-[320px] object-contain rounded-[18px] bg-white p-3" loading="lazy"></div></div>
        </div>
      </div>

      <!-- 8. WORKFLOW / HOW IT WORKS -->
      <div class="max-w-7xl mx-auto px-6 py-20">
        <div class="text-center max-w-2xl mx-auto mb-12">
          <p class="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue mb-2">Luồng Vận Hành</p>
          <h2 class="tk-sec-title text-3xl sm:text-4xl font-extrabold text-tk-navy">Bắt đầu triển khai dễ dàng</h2>
        </div>
        <div id="detailWorkflow" class="grid sm:grid-cols-2 lg:grid-cols-4 gap-5"><?php foreach ($tk_product_workflow as $index => $step) { ?><article class="p-5 rounded-2xl bg-white border border-tk-line"><span class="text-xs font-extrabold text-tk-red"><?= str_pad((string)($index + 1), 2, '0', STR_PAD_LEFT) ?></span><h3 class="mt-3 font-extrabold text-tk-navy"><?= tk_site_e($step[0]) ?></h3><p class="mt-2 text-xs leading-relaxed text-tk-muted"><?= tk_site_e($step[1]) ?></p></article><?php } ?></div>
      </div>

      <!-- 9. GUIDES ($hdsd_article) & VIDEO ($video_sp) -->
      <div id="pd-guides" class="bg-tk-mist border-y border-tk-line py-20">
        <div class="max-w-7xl mx-auto px-6 grid lg:grid-cols-12 gap-12">
          <div class="lg:col-span-6 space-y-6">
            <div>
              <p class="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue mb-2">Bắt Đầu Sử Dụng</p>
              <h2 class="text-2xl sm:text-3xl font-extrabold text-tk-navy">Tài liệu hướng dẫn</h2>
            </div>
            <div id="detailGuides" class="space-y-3">
              <?php foreach (($tk_product_resources ?? array()) as $tk_resource) { $tk_resource_kind = strtolower((string)($tk_resource['kind'] ?? '')); if (!in_array($tk_resource_kind, array('pdf', 'word'), true)) continue; $tk_resource_tone = $tk_resource_kind === 'pdf' ? 'text-tk-red bg-tk-red-soft' : 'text-tk-blue bg-tk-blue-soft'; ?>
                <a href="<?= tk_site_e($tk_resource['url']) ?>" target="_blank" rel="noopener noreferrer" class="group flex items-center gap-4 p-4 rounded-2xl bg-white border border-tk-line hover:shadow-md transition">
                  <span class="w-11 h-11 shrink-0 rounded-xl <?= $tk_resource_tone ?> grid place-items-center" aria-hidden="true"><svg viewBox="0 0 24 24" class="w-6 h-6" fill="none"><path d="M6 3.5h8l4 4v13H6z" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/><path d="M14 3.8v4h4M8.5 12h7M8.5 15h7" stroke="currentColor" stroke-width="1.5" stroke-linecap="round"/></svg></span>
                  <span class="flex-1 min-w-0"><small class="block text-[10px] font-bold uppercase tracking-widest <?= $tk_resource_kind === 'pdf' ? 'text-tk-red' : 'text-tk-blue' ?>"><?= tk_site_e($tk_resource['type_label']) ?></small><strong class="mt-1 block text-sm text-tk-navy"><?= tk_site_e($tk_resource['title']) ?></strong></span><b class="shrink-0 <?= $tk_resource_kind === 'pdf' ? 'text-tk-red' : 'text-tk-blue' ?>" aria-hidden="true">↗</b>
                </a>
              <?php } ?>
              <?php if (!empty($hdsd_article) && is_array($hdsd_article)) { foreach ($hdsd_article as $index => $guide) { ?><a href="<?= tk_site_e($guide[$sluglang] ?? '#') ?>" class="group flex items-center gap-4 p-4 rounded-2xl bg-white border border-tk-line hover:border-tk-blue/50 hover:shadow-md transition"><span class="w-10 h-10 rounded-xl bg-tk-blue-soft text-tk-blue grid place-items-center font-extrabold"><?= str_pad((string)($index + 1), 2, '0', STR_PAD_LEFT) ?></span><span class="flex-1"><small class="block text-[10px] font-bold uppercase tracking-widest text-tk-muted">Hướng dẫn</small><strong class="mt-1 block text-sm text-tk-navy"><?= tk_site_e($guide['ten' . $lang] ?? '') ?></strong></span><b class="text-tk-blue">→</b></a><?php } } ?>
            </div>
          </div>
          <div class="lg:col-span-6 space-y-6">
            <div>
              <p class="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-red mb-2">Video Trải Nghiệm</p>
              <h2 class="text-2xl sm:text-3xl font-extrabold text-tk-navy">Xem thao tác trực quan</h2>
            </div>
            <div id="detailVideos" class="grid sm:grid-cols-2 gap-4">
              <?php
              $tk_detail_video_cards = array();
              foreach (($video_sp ?? array()) as $video) {
                  $url = (string)($video['link_video'] ?? '');
                  $video_title_source = trim((string)($video['ten' . $lang] ?? ''));
                  if ($tk_product_key === 'hdschool' && $video_title_source === 'Hướng dẫn thanh toán học phí trên Ứng dụng HDSchool') continue;
                  if (preg_match('/(?:youtu\\.be\\/|youtube\\.com\\/(?:watch\\?.*v=|embed\\/|shorts\\/))([a-zA-Z0-9_-]{11})/', $url, $match)) {
                      $tk_detail_video_cards[] = array($video_title_source, 'https://img.youtube.com/vi/' . $match[1] . '/hqdefault.jpg', $url);
                  }
              }
              $tk_product_video_resources = array_values(array_filter(($tk_product_resources ?? array()), function ($resource) { return ($resource['kind'] ?? '') === 'video'; }));
              foreach ($tk_product_video_resources as $tk_video_resource_index => $tk_video_resource) { $tk_video_poster = $tk_product_demo_images[$tk_video_resource_index] ?? ($tk_product_primary_image ?? 'assets/images/titkul/titkul-company-logo.png'); ?>
                <button type="button" data-video-title="<?= tk_site_e($tk_video_resource['title']) ?>" data-video-url="<?= tk_site_e($tk_video_resource['url']) ?>" data-video-img="<?= tk_site_e($tk_video_poster) ?>" class="tk-video-trigger group block w-full text-left overflow-hidden rounded-2xl border border-tk-line bg-white hover:shadow-lg transition cursor-pointer">
                  <span class="relative block aspect-video overflow-hidden bg-tk-mist"><img src="<?= tk_site_e($tk_video_poster) ?>" alt="<?= tk_site_e($tk_video_resource['title']) ?>" class="h-full w-full object-cover group-hover:scale-105 transition duration-500" loading="lazy"><span class="absolute inset-0 grid place-items-center bg-tk-navy/10"><span class="grid place-items-center w-12 h-12 rounded-full bg-tk-red text-white shadow-lg"><svg viewBox="0 0 24 24" class="w-6 h-6" fill="currentColor" aria-hidden="true"><path d="M8 5.8c0-.8.9-1.3 1.6-.8l9.1 5.2a.9.9 0 0 1 0 1.6l-9.1 5.2A.9.9 0 0 1 8 16.2z"/></svg></span></span></span>
                  <span class="block p-3"><small class="block text-[10px] font-bold uppercase tracking-widest text-tk-red"><?= tk_site_e($tk_video_resource['type_label']) ?></small><strong class="mt-1 block text-sm text-tk-navy"><?= tk_site_e($tk_video_resource['title']) ?></strong><span class="mt-2 block text-xs font-bold text-tk-blue">Xem video ↗</span></span>
                </button>
              <?php }
              foreach ($tk_detail_video_cards as $video) { $video_title = $video[0]; $video_image = $video[1]; $video_url = $video[2]; ?>
                <button type="button" data-video-title="<?= tk_site_e($video_title) ?>" data-video-url="<?= tk_site_e($video_url) ?>" data-video-img="<?= tk_site_e($video_image) ?>" class="tk-video-trigger group block w-full text-left overflow-hidden rounded-2xl border border-tk-line bg-white hover:shadow-lg transition cursor-pointer"><span class="relative block aspect-video overflow-hidden bg-tk-mist"><img src="<?= tk_site_e($video_image) ?>" alt="<?= tk_site_e($video_title) ?>" class="h-full w-full object-cover group-hover:scale-105 transition duration-500"><span class="absolute inset-0 grid place-items-center"><span class="w-11 h-11 rounded-full bg-tk-red text-white grid place-items-center">▶</span></span></span><strong class="block p-3 text-xs text-tk-navy"><?= tk_site_e($video_title) ?></strong></button>
              <?php } ?>
              <?php if (empty($tk_detail_video_cards) && empty($tk_product_video_resources)) { ?><div class="sm:col-span-2 rounded-2xl border border-dashed border-tk-line bg-white p-8 text-center"><p class="text-sm font-bold text-tk-navy">Video trải nghiệm đang được cập nhật</p><p class="mt-1 text-xs text-tk-muted">TITKUL sẽ bổ sung video hướng dẫn sử dụng tại đây.</p></div><?php } ?>
            </div>
          </div>
        </div>
      </div>

      <!-- 10. FAQ ACCORDION -->
      <?php if ($tk_product_key === 'hdschool') { ?>
      <div id="pd-faq" class="max-w-4xl mx-auto px-6 py-20">
        <div class="text-center mb-10 space-y-2">
          <p class="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue">Hỏi Đáp Thường Gặp</p>
          <h2 class="tk-sec-title text-3xl font-extrabold text-tk-navy">Giải đáp nhanh trước khi triển khai</h2>
        </div>
        <div id="detailFaqs" class="space-y-3"><?php foreach ($tk_product_faqs as $index => $faq) { ?><div class="rounded-2xl border border-tk-line bg-white overflow-hidden"><button type="button" class="tk-faq-btn w-full px-6 py-4 text-left flex items-center justify-between gap-4 cursor-pointer hover:bg-tk-mist/60 transition" aria-expanded="<?= $index === 0 ? 'true' : 'false' ?>"><span class="text-sm font-extrabold text-tk-navy"><?= tk_site_e($faq[0]) ?></span><span class="tk-faq-icon shrink-0 w-7 h-7 rounded-full bg-tk-blue-soft text-tk-blue grid place-items-center text-sm font-bold transition-transform"><?= $index === 0 ? '−' : '+' ?></span></button><div class="tk-faq-body px-6 pb-5 text-sm text-tk-muted leading-relaxed<?= $index === 0 ? '' : ' hidden' ?>"><?= tk_site_e($faq[1]) ?></div></div><?php } ?></div>
      </div>

      <?php } ?>

      <!-- 11. RELATED PRODUCTS ($product) -->
      <div class="bg-tk-mist border-t border-tk-line py-20">
        <div class="max-w-7xl mx-auto px-6">
          <div class="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-10">
            <div>
              <p class="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue mb-2">Hệ Sinh Thái Liên Kết</p>
              <h2 class="text-2xl sm:text-3xl font-extrabold text-tk-navy">Kết hợp mượt mà với sản phẩm khác</h2>
            </div>
            <a href="#products" data-view-link="products" class="text-sm font-bold text-tk-blue hover:text-tk-red transition">Tất cả sản phẩm →</a>
          </div>
            <div id="detailRelated" class="grid md:grid-cols-3 gap-6"><?php foreach (($tk_product_catalog ?? array()) as $related) { if ((string)$related['key'] === (string)$tk_product_key) continue; $related_title = (string)$related['title']; $related_href = (string)$related['href']; $related_image = !empty($related['images'][0]) ? $related['images'][0] : 'assets/images/titkul/practical/school-solution-demo.png'; ?><a href="<?= tk_site_e($related_href) ?>" class="group text-left p-5 rounded-2xl bg-white border border-tk-line hover:border-tk-blue/50 hover:shadow-lg transition flex flex-col"><div class="h-44 rounded-xl bg-tk-mist border border-slate-100 p-3 flex items-center justify-center mb-4 overflow-hidden"><img src="<?= tk_site_e($related_image) ?>" alt="<?= tk_site_e($related_title) ?>" class="h-full w-auto object-contain rounded-lg group-hover:scale-105 transition-transform duration-500" loading="lazy"></div><span class="text-[10px] font-bold uppercase tracking-widest text-tk-blue">TITKUL · <?= tk_site_e($related['badge']) ?></span><h3 class="text-lg font-extrabold text-tk-navy mt-1"><?= tk_site_e($related_title) ?></h3><span class="mt-3 text-xs font-bold text-tk-blue group-hover:text-tk-red transition">Xem trang giới thiệu →</span></a><?php } ?></div>
        </div>
      </div>

      <!-- 12. PRODUCT-SPECIFIC CTA -->
      <div class="bg-white border-t border-tk-line py-16">
        <div class="max-w-5xl mx-auto px-6 text-center space-y-5">
          <p class="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-red">Tư Vấn &amp; Demo Trực Tiếp</p>
          <h2 id="detailCtaTitle" class="text-3xl sm:text-4xl font-extrabold text-tk-navy">Trải nghiệm <?= tk_site_e($tk_product_title) ?> cùng đội ngũ TITKUL</h2>
          <p class="text-tk-muted max-w-2xl mx-auto">Để lại thông tin để TITKUL chuẩn bị buổi giới thiệu trực tiếp phù hợp với quy mô và nhu cầu của nhà trường.</p>
          <div class="flex flex-wrap justify-center gap-3">
            <a href="#contact" data-view-link="contact" class="px-8 py-3.5 rounded-full bg-tk-blue hover:bg-tk-blue-dark text-white font-bold text-sm shadow-lg transition">Đăng ký demo sản phẩm ↗</a>
            <a href="#casestudy" data-view-link="casestudy" class="px-7 py-3.5 rounded-full border border-tk-line hover:border-tk-red text-tk-navy font-bold text-sm transition">Xem hoạt động offline</a>
          </div>
        </div>
      </div>
    </section>
