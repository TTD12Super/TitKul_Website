<?php
$tk_news_items = isset($news) && is_array($news) ? array_values($news) : array();
$tk_news_title = !empty($title_cat) ? (string)$title_cat : (!empty($title_crumb) ? (string)$title_crumb : 'Tin tức');
$tk_news_badges = array('case-study' => 'Câu chuyện TITKUL', 'huong-dan' => 'Thư viện hướng dẫn', 'dich-vu' => 'Dịch vụ TITKUL', 'video' => 'Video', 'tin-tuc' => 'Tin tức');
$tk_news_badge = $tk_news_badges[$type] ?? 'TITKUL';
$tk_news_fallback = 'assets/images/titkul/practical/digital-transformation-event.png';
$tk_case_stories = array();
if ($type === 'case-study') {
        $tk_case_visuals = array(
        'assets/images/titkul/section-4/hd-school/hd-school-01.jpeg',
        'assets/images/titkul/section-4/hd-school/hd-school-02.webp',
        'assets/images/titkul/case-studies/h2school-growth.webp',
        'assets/images/titkul/section-4/miniapp/miniapp-new-01.webp',
    );
    $tk_case_seen = array();
    foreach ($tk_news_items as $case_item) {
        $case_name = trim((string)($case_item['ten' . $lang] ?? ''));
        $case_slug = trim((string)($case_item[$sluglang] ?? ''));
        if ($case_name === '' || $case_slug === '') continue;
        $case_key = strtolower(trim(preg_replace('/\s+/u', ' ', strip_tags($case_name))));
        if (isset($tk_case_seen[$case_key])) continue;
        $tk_case_seen[$case_key] = true;
        $case_item['_visual_fallback'] = $tk_case_visuals[count($tk_case_stories) % count($tk_case_visuals)];
        $tk_case_stories[] = $case_item;
    }
}

if ($type === 'case-study' && empty($row_detail['id'])) {
    include __DIR__ . '/prototype-views/casestudy.php';
} elseif (!empty($row_detail['id'])) {
    $tk_detail_title = (string)($row_detail['ten' . $lang] ?? '');
    $tk_detail_intro = tk_site_text($row_detail['mota' . $lang] ?? '');
    $tk_detail_body = htmlspecialchars_decode((string)($row_detail['noidung' . $lang] ?? ''));
    $tk_detail_is_illustrative = $type === 'case-study' && strpos($tk_detail_title, 'Tình huống minh họa:') === 0;
    $tk_detail_fallback = $tk_news_fallback;
    if ($tk_detail_is_illustrative) {
        $tk_detail_fallback = strpos($tk_detail_title, 'tăng trưởng') !== false
            ? 'assets/images/titkul/case-studies/h2school-growth.webp'
            : 'assets/images/titkul/section-4/miniapp/miniapp-new-01.webp';
    }
    $tk_detail_image = tk_site_image($tk_detail_is_illustrative ? '' : ($row_detail['photo'] ?? ''), UPLOAD_NEWS_L, $tk_detail_fallback);
?>
<section data-view="news-detail" class="bg-white">
  <div class="bg-white tk-grid-light border-b border-tk-line py-16"><div class="max-w-4xl mx-auto px-6 space-y-4"><a href="tin-tuc" class="text-sm font-bold text-tk-blue hover:text-tk-red transition">← Quay lại Tin tức</a><span class="block text-xs font-bold uppercase tracking-widest text-tk-red"><?= tk_site_e($tk_news_badge) ?><?php if (!$tk_detail_is_illustrative) { ?> · <?= tk_site_e(tk_site_date($row_detail['ngaytao'] ?? 0)) ?><?php } ?></span><h1 class="tk-hero-title text-3xl sm:text-5xl font-extrabold text-tk-navy leading-tight"><?= tk_site_e($tk_detail_title) ?></h1></div></div>
  <div class="max-w-5xl mx-auto px-6 py-14 grid lg:grid-cols-12 gap-10">
    <article class="lg:col-span-8 min-w-0 space-y-6 text-tk-muted leading-relaxed">
      <img src="<?= tk_site_e($tk_detail_image) ?>" alt="<?= tk_site_e($tk_detail_title) ?>" class="rounded-2xl border border-tk-line shadow-md w-full" fetchpriority="high">
      <?php if ($tk_detail_intro !== '') { ?><p class="text-lg sm:text-xl font-semibold text-tk-navy leading-relaxed"><?= tk_site_e($tk_detail_intro) ?></p><?php } ?>
      <?php if ($type === 'case-study' && !empty($cs_stats)) { ?><div class="grid sm:grid-cols-2 lg:grid-cols-4 gap-3"><?php foreach ($cs_stats as $stat) { ?><div class="rounded-2xl border border-tk-line bg-tk-mist p-4"><strong class="block text-2xl font-extrabold text-tk-blue"><?= tk_site_e($stat['link_video'] ?? '') ?></strong><span class="mt-1 block text-xs font-semibold text-tk-muted"><?= tk_site_e($stat['tenvi'] ?? '') ?></span></div><?php } ?></div><?php } ?>
      <?php if ($tk_detail_body !== '') { ?><div class="rich-content max-w-none"><?= $tk_detail_body ?></div><?php } ?>
      <?php if ($type === 'case-study' && !empty($cs_quote['tenvi'])) { ?><blockquote class="rounded-2xl bg-tk-mist border-l-4 border-tk-red p-6 text-base italic text-tk-navy">“<?= tk_site_e(tk_site_text($cs_quote['tenvi'])) ?>”<?php if (!empty($cs_quote['link_video'])) { ?><cite class="mt-3 block text-sm not-italic text-tk-muted"><?= tk_site_e(tk_site_text($cs_quote['link_video'])) ?></cite><?php } ?></blockquote><?php } ?>
      <?php if (!empty($hinhanhtt) && is_array($hinhanhtt)) { ?><section class="pt-6"><p class="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue">Hình ảnh thực tế</p><h2 class="mt-2 text-2xl font-extrabold text-tk-navy">Khoảnh khắc triển khai</h2><div class="mt-5 grid sm:grid-cols-2 gap-4"><?php foreach ($hinhanhtt as $image) { $gallery_src = tk_site_image($image['photo'] ?? '', UPLOAD_NEWS_L, $tk_detail_image); $gallery_title = !empty($image['tenvi']) ? $image['tenvi'] : $tk_detail_title; ?><figure data-lightbox="<?= tk_site_e($gallery_src) ?>" data-caption="<?= tk_site_e($gallery_title) ?>" class="cursor-zoom-in overflow-hidden rounded-2xl border border-tk-line bg-white"><img src="<?= tk_site_e($gallery_src) ?>" alt="<?= tk_site_e($gallery_title) ?>" class="w-full aspect-[4/3] object-cover" loading="lazy"><?php if (!empty($image['tenvi'])) { ?><figcaption class="p-3 text-sm font-semibold text-tk-navy"><?= tk_site_e($image['tenvi']) ?></figcaption><?php } ?></figure><?php } ?></div></section><?php } ?>
      <?php if (!empty($video_tinhnang) && is_array($video_tinhnang)) { ?><section class="pt-6"><p class="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-red">Video</p><h2 class="mt-2 text-2xl font-extrabold text-tk-navy">Xem nội dung liên quan</h2><div class="mt-5 grid sm:grid-cols-2 gap-4"><?php foreach ($video_tinhnang as $video_item) { $url = (string)($video_item['link_video'] ?? ''); $id = preg_match('~(?:youtu\\.be/|youtube\\.com/(?:watch\\?.*v=|embed/|shorts/))([a-zA-Z0-9_-]{11})~', $url, $m) ? $m[1] : ''; if ($id === '') continue; ?><a href="<?= tk_site_e($url) ?>" target="_blank" rel="noopener" class="group overflow-hidden rounded-2xl border border-tk-line"><img class="aspect-video w-full object-cover group-hover:scale-[1.02] transition" src="https://img.youtube.com/vi/<?= tk_site_e($id) ?>/hqdefault.jpg" alt="<?= tk_site_e($video_item['ten' . $lang] ?? 'Video TITKUL') ?>" loading="lazy"><strong class="block p-4 text-sm text-tk-navy"><?= tk_site_e($video_item['ten' . $lang] ?? '') ?></strong></a><?php } ?></div></section><?php } ?>
    </article>
    <aside class="lg:col-span-4"><div class="sticky top-28 p-6 rounded-2xl bg-tk-mist border border-tk-line space-y-4"><span class="w-8 h-1 bg-tk-red block"></span><h2 class="text-xl font-extrabold text-tk-navy">Cần trao đổi thêm?</h2><p class="text-sm text-tk-muted">Liên hệ trực tiếp đội ngũ TITKUL để trao đổi nhu cầu của đơn vị bạn.</p><a href="lien-he" class="block text-center py-3 rounded-full bg-tk-blue hover:bg-tk-blue-dark text-white font-bold text-sm transition">Liên hệ TITKUL ↗</a><?php if (!empty($tk_news_items)) { ?><div class="border-t border-tk-line pt-4"><p class="text-[10px] font-bold uppercase tracking-widest text-tk-red">Bài viết liên quan</p><?php foreach (array_slice($tk_news_items, 0, 3) as $related) { ?><a href="<?= tk_site_e($related[$sluglang] ?? '#') ?>" class="mt-3 block text-sm font-bold text-tk-navy hover:text-tk-blue"><?= tk_site_e($related['ten' . $lang] ?? '') ?></a><?php } ?></div><?php } ?></div></aside>
  </div>
</section>
<?php
} else {
    $tk_first = $tk_news_items[0] ?? array();
    $tk_first_title = (string)($tk_first['ten' . $lang] ?? '');
    $tk_first_href = (string)($tk_first[$sluglang] ?? 'tin-tuc');
    $tk_first_image = tk_site_image($tk_first['photo'] ?? '', UPLOAD_NEWS_L, $tk_news_fallback);
?>
<section data-view="news" class="bg-white">
  <div class="relative overflow-hidden bg-white tk-dot-light border-b border-tk-line py-16 lg:py-20"><div class="absolute -right-20 -top-20 w-72 h-72 rounded-full border border-dashed border-tk-blue/18 tk-spin-slow pointer-events-none"></div><div class="relative z-10 max-w-7xl mx-auto px-6 text-center space-y-4"><span class="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-tk-blue-soft text-tk-blue text-[11px] font-bold uppercase tracking-[0.16em]"><span class="w-1.5 h-1.5 rounded-full bg-tk-red"></span><?= tk_site_e($tk_news_badge) ?></span><h1 class="tk-hero-title text-4xl sm:text-5xl font-extrabold tracking-tight text-tk-navy"><?= tk_site_e($tk_news_title) ?></h1><?php if (!empty($mota_page)) { ?><p class="text-tk-muted text-base sm:text-lg max-w-2xl mx-auto"><?= tk_site_e(tk_site_text($mota_page)) ?></p><?php } ?></div></div>
      <div class="max-w-7xl mx-auto px-6 py-16 space-y-14">
    <?php if (!empty($tk_news_items)) { ?>
    <div class="grid lg:grid-cols-12 gap-6">
      <a href="<?= tk_site_e($tk_first_href) ?>" class="lg:col-span-7 group relative rounded-3xl overflow-hidden border border-tk-line bg-white shadow-[0_12px_36px_rgba(7,27,67,0.07)] hover:shadow-[0_22px_50px_rgba(7,27,67,0.12)] transition-all flex flex-col"><div class="relative h-[300px] sm:h-[360px] overflow-hidden"><img src="<?= tk_site_e($tk_first_image) ?>" alt="<?= tk_site_e($tk_first_title) ?>" class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-700"><span class="absolute top-4 left-4 px-3.5 py-1 rounded-full bg-tk-red text-white text-[11px] font-bold uppercase tracking-wider shadow">Nổi bật</span></div><div class="p-7 space-y-3 flex-1 flex flex-col justify-between bg-white"><div class="space-y-2.5"><h2 class="text-2xl sm:text-3xl font-extrabold text-tk-navy leading-snug group-hover:text-tk-blue transition"><?= tk_site_e($tk_first_title) ?></h2><p class="text-sm text-tk-muted leading-relaxed"><?= tk_site_e(tk_site_text($tk_first['mota' . $lang] ?? '')) ?></p></div><div class="flex items-center justify-between pt-3 text-xs font-semibold text-tk-muted border-t border-slate-100"><time><?= tk_site_e(tk_site_date($tk_first['ngaytao'] ?? 0)) ?></time><span class="text-tk-blue font-bold group-hover:translate-x-1 transition-transform">Xem chi tiết →</span></div></div></a>
      <div class="lg:col-span-5 flex flex-col gap-6"><?php foreach (array_slice($tk_news_items, 1, 2) as $item) { $title = (string)($item['ten' . $lang] ?? ''); $href = (string)($item[$sluglang] ?? '#'); $image = tk_site_image($item['photo'] ?? '', UPLOAD_NEWS_L, $tk_news_fallback); ?><a href="<?= tk_site_e($href) ?>" class="group flex-1 rounded-3xl overflow-hidden border border-tk-line bg-white shadow-sm hover:shadow-xl transition flex flex-col"><div class="h-44 overflow-hidden"><img src="<?= tk_site_e($image) ?>" alt="<?= tk_site_e($title) ?>" class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-700" loading="lazy"></div><div class="p-5 flex-1 flex flex-col justify-between"><div><h3 class="text-base font-extrabold text-tk-navy group-hover:text-tk-blue transition leading-snug"><?= tk_site_e($title) ?></h3><p class="text-xs text-tk-muted mt-1.5 leading-relaxed"><?= tk_site_e(tk_site_text($item['mota' . $lang] ?? '')) ?></p></div><time class="text-[11px] font-semibold text-tk-muted mt-3"><?= tk_site_e(tk_site_date($item['ngaytao'] ?? 0)) ?></time></div></a><?php } ?></div>
    </div>
    <div class="flex items-center gap-4"><span class="h-[1px] flex-1 bg-tk-line"></span><span class="text-[11px] font-bold uppercase tracking-[0.18em] text-tk-muted">Bài viết khác</span><span class="h-[1px] flex-1 bg-tk-line"></span></div>
    <?php if (count($tk_news_items) > 3) { ?><div class="grid sm:grid-cols-2 lg:grid-cols-3 gap-7"><?php foreach (array_slice($tk_news_items, 3) as $index => $item) { $title = (string)($item['ten' . $lang] ?? ''); $href = (string)($item[$sluglang] ?? '#'); $image = tk_site_image($item['photo'] ?? '', UPLOAD_NEWS_L, $tk_news_fallback); ?><article class="tk-reveal group rounded-2xl overflow-hidden border border-tk-line bg-white hover:border-tk-blue/40 hover:shadow-lg transition flex flex-col"><a href="<?= tk_site_e($href) ?>" class="h-48 overflow-hidden"><img src="<?= tk_site_e($image) ?>" alt="<?= tk_site_e($title) ?>" class="w-full h-full object-cover group-hover:scale-105 transition-transform duration-700" loading="lazy"></a><div class="p-6 flex-1 flex flex-col"><time class="text-[11px] font-semibold text-tk-muted"><?= tk_site_e(tk_site_date($item['ngaytao'] ?? 0)) ?></time><h3 class="text-lg font-extrabold text-tk-navy mt-1.5 mb-2 group-hover:text-tk-blue transition leading-snug"><a href="<?= tk_site_e($href) ?>"><?= tk_site_e($title) ?></a></h3><p class="text-sm text-tk-muted flex-1 line-clamp-2"><?= tk_site_e(tk_site_text($item['mota' . $lang] ?? '')) ?></p><a href="<?= tk_site_e($href) ?>" class="mt-4 text-sm font-bold text-tk-blue hover:text-tk-red transition">Xem chi tiết →</a></div></article><?php } ?></div><?php } ?>
    <?= tk_site_pagination($total ?? count($tk_news_items), $per_page ?? 6, $curPage ?? ($_GET['p'] ?? 1)) ?>
    <?php } else { ?><div class="rounded-2xl border border-dashed border-tk-line bg-tk-mist p-12 text-center"><h2 class="text-xl font-bold text-tk-navy">Chưa có bài viết</h2></div><?php } ?>
  </div>
</section>
<?php } ?>
