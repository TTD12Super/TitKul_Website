<?php  
	if(!defined('SOURCES')) die("Error");

	/* Lấy tất cả video */
	$where = "";
	$where = "type = ? and hienthi > 0 and tenvi <> ?";
	$params = array($type, 'Hướng dẫn thanh toán học phí trên Ứng dụng HDSchool');

	$curPage = $get_page;
	$per_page = 10;
	/* Chừa một vị trí đầu trang cho video giới thiệu công ty. */
	if($curPage <= 1)
	{
		$startpoint = 0;
		$pageLimit = $per_page - 1;
	}
	else
	{
		$startpoint = (($curPage - 1) * $per_page) - 1;
		$pageLimit = $per_page;
	}
	$limit = " limit ".$startpoint.",".$pageLimit;
	$sql = "select photo, video, tenvi from #_news where $where order by stt,id desc $limit";
	$video = $d->rawQuery($sql,$params);
	$sqlNum = "select count(*) as 'num' from #_news where $where order by stt,id desc";
	$count = $d->rawQueryOne($sqlNum,$params);
	$total = (int)$count['num'] + 1;
	if($curPage <= 1)
	{
		$companyVideoId = '1HtgEjqED1LygDM6dpWxcXKCqA0ssngM8';
		array_unshift($video, array(
			'tenvi' => 'Giới thiệu công ty TitKul',
			'video' => 'https://drive.google.com/file/d/'.$companyVideoId.'/view?usp=sharing',
			'photo' => '/assets/images/titkul/titkul-company-logo.png'
		));
	}
	$url = $func->getCurrentPageURL();
	$paging = $func->pagination($total,$per_page,$curPage,$url);

	/* SEO */
	$seopage = $d->rawQueryOne("select * from #_seopage where type = ? limit 0,1",array($type));
	$seo->setSeo('h1',$title_crumb);
	if(!empty($seopage['title'.$seolang])) $seo->setSeo('title',$seopage['title'.$seolang]);
	else $seo->setSeo('title',$title_crumb);
	if(!empty($seopage['keywords'.$seolang])) $seo->setSeo('keywords',$seopage['keywords'.$seolang]);
	if(!empty($seopage['description'.$seolang])) $seo->setSeo('description',$seopage['description'.$seolang]);
	$seo->setSeo('url',$func->getPageURL());
	$img_json_bar = (isset($seopage['options']) && $seopage['options'] != '') ? json_decode($seopage['options'],true) : null;
	if(!empty($seopage['photo']))
	{
		if($img_json_bar == null || ($img_json_bar['p'] != $seopage['photo']))
		{
			$img_json_bar = $func->getImgSize($seopage['photo'],UPLOAD_SEOPAGE_L.$seopage['photo']);
			$seo->updateSeoDB(json_encode($img_json_bar),'seopage',$seopage['id']);
		}
		if(count($img_json_bar) > 0)
		{
			$seo->setSeo('photo',$config_base.THUMBS.'/'.$img_json_bar['w'].'x'.$img_json_bar['h'].'x2/'.UPLOAD_SEOPAGE_L.$seopage['photo']);
			$seo->setSeo('photo:width',$img_json_bar['w']);
			$seo->setSeo('photo:height',$img_json_bar['h']);
			$seo->setSeo('photo:type',$img_json_bar['m']);
		}
	}

	/* breadCrumbs */
	if(isset($title_crumb) && $title_crumb != '') $breadcr->setBreadCrumbs($com,$title_crumb);
	$breadcrumbs = $breadcr->getBreadCrumbs();
?>
