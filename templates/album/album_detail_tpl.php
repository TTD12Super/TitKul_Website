<div class="title-main tw:mb-7 tw:text-center"><span><?=$row_detail['ten'.$lang]?></span></div>
<div class="content-main album-gallery w-clear tw:mx-auto tw:max-w-7xl tw:px-5">
    <?php if(count($hinhanhsp)>0) { ?>
    	<div class="loadkhung_tailalbum">
    	<?php for($i=0;$i<count($hinhanhsp);$i++) { ?>
        <a class="tw:overflow-hidden tw:rounded-2xl tw:border tw:border-slate-200 tw:bg-white tw:p-2 tw:shadow-sm tw:transition-transform tw:duration-200 tw:hover:-translate-y-1" rel="album-<?=$row_detail['id']?>" href="<?=UPLOAD_PRODUCT_L.$hinhanhsp[$i]['photo']?>" title="<?=$row_detail['ten'.$lang]?>">
            <img onerror="this.src='<?=THUMBS?>/480x360x2/assets/images/noimage.png';" src="<?=THUMBS?>/480x360x1/<?=UPLOAD_PRODUCT_L.$hinhanhsp[$i]['photo']?>" alt="<?=$row_detail['ten'.$lang]?>"/>
        </a>
    	<?php } ?>
    	</div>
    <?php } else { ?>
        <div class="alert alert-warning" role="alert">
            <strong><?=khongtimthayketqua?></strong>
        </div>
    <?php } ?>
</div>
