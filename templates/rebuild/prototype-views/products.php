<?php
$tk_catalog_products = tk_site_core_products($tk_products, $lang, $sluglang);
$tk_catalog_description = $tk_products_desc !== ''
    ? $tk_products_desc
    : 'Hệ sinh thái TITKUL được xây dựng đồng bộ từ cổng quản trị trường học trên trình duyệt desktop đến ứng dụng di động HDSchool, H2School và Zalo MiniApp. Mỗi nền tảng giải quyết đúng nhu cầu của từng nhóm người dùng — từ Ban Giám Hiệu, giáo viên, bộ phận bán trú đến phụ huynh và học sinh — giúp thông tin xuyên suốt và dễ tiếp cận hơn mỗi ngày.';
?>
<section data-view="products" class="bg-white">
  <div class="bg-white tk-dot-light border-b border-tk-line py-16 lg:py-20">
    <div class="max-w-7xl mx-auto px-6">
      <p class="text-xs font-bold uppercase tracking-[0.16em] text-tk-blue mb-3">Giải Pháp TITKUL</p>
      <h1 class="tk-hero-title text-4xl sm:text-5xl font-extrabold text-tk-navy max-w-3xl">Hệ sinh thái <span class="tk-text-shimmer">4 nền tảng số</span></h1>
      <p class="text-tk-muted mt-3 max-w-3xl leading-relaxed"><?= tk_site_e($tk_catalog_description) ?></p>
    </div>
  </div>
  <div class="max-w-7xl mx-auto px-6 py-16 grid md:grid-cols-2 gap-7 data-content">
    <?php foreach ($tk_catalog_products as $index => $item) {
        $images = array_slice($item['images'], 0, $item['key'] === 'website' ? 1 : 2);
        $accent = $item['key'] === 'h2school' ? 'text-tk-red' : 'text-tk-blue';
        $button = $item['key'] === 'website' ? 'bg-tk-blue hover:bg-tk-blue-dark' : ($item['key'] === 'h2school' ? 'bg-tk-red hover:bg-tk-navy' : ($index === 1 ? 'bg-tk-navy hover:bg-tk-blue' : 'bg-tk-blue hover:bg-tk-navy'));
    ?>
      <article data-tilt class="tk-reveal tk-tilt <?= $item['key'] === 'website' ? 'tk-beam-card shadow-sm' : 'rounded-2xl border border-tk-line bg-white p-7 shadow-sm' ?> hover:shadow-xl transition flex flex-col">
        <div class="rounded-[18px] bg-white p-7 flex flex-col h-full">
          <div class="h-56 rounded-xl bg-tk-mist border border-slate-100 p-3 flex items-center justify-center gap-4 mb-5 overflow-hidden">
            <?php foreach ($images as $image) { ?><img src="<?= tk_site_e($image) ?>" alt="<?= tk_site_e($item['title']) ?>" class="h-full w-auto max-w-[48%] object-contain rounded-lg shadow-sm" loading="lazy"><?php } ?>
          </div>
          <span class="text-[11px] font-bold uppercase tracking-widest <?= $accent ?>"><?= str_pad((string)($index + 1), 2, '0', STR_PAD_LEFT) ?> · <?= tk_site_e($item['badge']) ?></span>
          <h2 class="text-2xl font-extrabold text-tk-navy mt-1"><?= tk_site_e($item['title']) ?></h2>
          <p class="text-sm text-tk-muted mt-2 mb-5 flex-1 leading-relaxed"><?= tk_site_e($item['description']) ?></p>
          <a href="<?= tk_site_e($item['href']) ?>" class="self-start px-5 py-2.5 rounded-full <?= $button ?> text-white text-sm font-bold transition">Xem trang giới thiệu →</a>
        </div>
      </article>
    <?php } ?>
  </div>
  <?php if (!empty($paging)) { ?><div class="max-w-7xl mx-auto px-6 pb-14"><nav aria-label="Phân trang" class="flex justify-center site-pagination"><?= $paging ?></nav></div><?php } ?>
</section>
