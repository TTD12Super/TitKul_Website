<!-- 
 Bản cũ: 
    <div class="breadCrumbs"><div class="wrap-content"><?= $breadcrumbs ?></div></div> 
 -->

<?php
/* 
 * BANNER + BREADCRUMB trang con (titkul)
 * $banner   : ảnh banner (sources/* set từ #_seopage.banner)
 * $breadcrumbs : chuỗi <ol class="breadcrumb"> dựng sẵn
 * H1: $seo->getSeo('h1') (fallback $title_crumb)
 *  */
$tk_h1 = $seo->getSeo('h1');
if (empty($tk_h1)) $tk_h1 = (isset($title_crumb)) ? $title_crumb : '';
?>
<div class="tk-pagebanner tw:relative tw:mb-8 tw:overflow-hidden tw:border-b tw:border-blue-100<?= (!empty($banner)) ? ' has-img' : ' tw:bg-gradient-to-br tw:from-blue-50 tw:via-white tw:to-indigo-50' ?>"
    <?php if (!empty($banner)) { ?>style="background-image:url('<?= UPLOAD_SEOPAGE_L . $banner ?>');" <?php } ?>>
    <div class="tk-pagebanner-overlay">
        <div class="fixwidth tw:relative tw:z-10 tw:mx-auto tw:max-w-6xl tw:px-5 tw:text-center">
            <!-- <?php if (!empty($tk_h1)) { ?>
                <h1 class="tk-pagebanner-title"><?= $tk_h1 ?></h1>
            <?php } ?>
            <div class="breadCrumbs tk-breadcrumb"><?= isset($breadcrumbs) ? $breadcrumbs : '' ?></div> -->
            <?php if(!empty($tk_h1)) { ?><h1 class="tk-pagebanner-title tw:mx-auto tw:max-w-4xl tw:tracking-tight"><?= $tk_h1 ?></h1> <?php } ?>
            <?php if(!empty($mota_page)) { ?><p class="tk-pagebanner-desc tw:mx-auto tw:max-w-3xl tw:leading-relaxed"><?= nl2br(strip_tags($mota_page)) ?></p> <?php } ?>
        </div>
    </div>
</div>
