<div class="title-main tw:mb-7 tw:text-center"><span><?=$title_crumb?></span></div>
<div class="content-main w-clear tw:mx-auto tw:max-w-7xl tw:px-5">
    <?php if(count($product)>0) { for($i=0;$i<count($product);$i++) { ?>
        <a class="album text-decoration-none tw:overflow-hidden tw:rounded-2xl tw:border tw:border-slate-200 tw:bg-white tw:p-2 tw:shadow-sm tw:transition-all tw:duration-200 tw:hover:-translate-y-1 tw:hover:shadow-xl" href="<?=$product[$i][$sluglang]?>" title="<?=$product[$i]['ten'.$lang]?>">
            <p class="pic-album scale-img tw:overflow-hidden tw:rounded-xl"><img onerror="this.src='<?=THUMBS?>/480x360x2/assets/images/noimage.png';" src="<?=THUMBS?>/480x360x1/<?=UPLOAD_PRODUCT_L.$product[$i]['photo']?>" alt="<?=$product[$i]['ten'.$lang]?>"/></p>
            <h3 class="name-album text-split"><?=$product[$i]['ten'.$lang]?></h3>
        </a>
    <?php } } else { ?>
        <div class="alert alert-warning" role="alert">
            <strong><?=khongtimthayketqua?></strong>
        </div>
    <?php } ?>
    <div class="clear"></div>
    <div class="pagination-home"><?=(isset($paging) && $paging != '') ? $paging : ''?></div>
</div>
