<?php
$tk_video_title = !empty($title_cat) ? $title_cat : (!empty($title_crumb) ? $title_crumb : 'Video');
$tk_video_items = isset($video) && is_array($video) ? $video : array();
?>
<section data-view="video" class="bg-white">
  <div class="bg-white tk-dot-light border-b border-tk-line py-16">
    <div class="max-w-7xl mx-auto px-6">
      <p class="text-xs font-bold uppercase tracking-[0.16em] text-tk-red mb-2">Thư Viện Video</p>
      <h1 class="tk-hero-title text-4xl sm:text-5xl font-extrabold text-tk-navy">Hoạt động &amp; giải pháp qua video</h1>
    </div>
  </div>
  <div class="max-w-7xl mx-auto px-6 py-16 grid sm:grid-cols-2 lg:grid-cols-3 gap-7 data-content">
    <?php foreach ($tk_video_items as $index => $item) {
        $video_url = trim((string)($item['video'] ?? ''));
        if ($video_url === '') continue;
        $video_title = (string)($item['ten' . $lang] ?? ($item['tenvi'] ?? 'Video TITKUL'));
        $video_id = preg_match('~(?:youtube\\.com|youtu\\.be)~i', $video_url) ? $func->getYoutube($video_url) : '';
        $video_photo = (string)($item['photo'] ?? '');
        $video_image = !empty($item['photo'])
            ? (preg_match('~^(?:https?://|/|assets/)~i', $video_photo) ? $video_photo : UPLOAD_NEWS_L . $video_photo)
            : ($video_id !== '' ? 'https://img.youtube.com/vi/' . rawurlencode($video_id) . '/hqdefault.jpg' : 'assets/images/titkul/practical/school-training.png');
    ?>
      <button type="button" data-video-title="<?= tk_site_e($video_title) ?>" data-video-img="<?= tk_site_e($video_image) ?>" data-video-url="<?= tk_site_e($video_url) ?>" class="tk-video-trigger text-left rounded-2xl overflow-hidden border border-tk-line bg-white shadow-sm hover:shadow-xl transition cursor-pointer group">
        <span class="relative block aspect-video overflow-hidden"><img src="<?= tk_site_e($video_image) ?>" alt="<?= tk_site_e($video_title) ?>" class="w-full h-full object-cover group-hover:scale-105 transition duration-500" loading="<?= (int)$index === 0 ? 'eager' : 'lazy' ?>"><span class="absolute inset-0 grid place-items-center bg-black/15"><span class="w-12 h-12 rounded-full bg-tk-red text-white grid place-items-center shadow-lg">▶</span></span></span>
        <span class="block p-5"><span class="text-[10px] font-bold text-tk-blue uppercase">Video / <?= str_pad((string)((int)$index + 1), 2, '0', STR_PAD_LEFT) ?></span><span class="mt-1 block text-base font-extrabold text-tk-navy"><?= tk_site_e($video_title) ?></span></span>
      </button>
    <?php } ?>
  </div>
  <?php if (!empty($paging)) { ?><nav aria-label="Phân trang" class="site-pagination max-w-7xl mx-auto px-6 pb-14 flex justify-center"><?= $paging ?></nav><?php } ?>
  <?php if (empty($tk_video_items)) { ?><div class="max-w-7xl mx-auto px-6 pb-16"><div class="tk-empty p-12 text-center rounded-2xl border border-dashed border-slate-300 bg-tk-mist"><h2 class="text-xl font-bold text-tk-navy">Chưa có video</h2></div></div><?php } ?>
</section>
