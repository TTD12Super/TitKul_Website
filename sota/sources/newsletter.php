<?php
	if(!defined('SOURCES')) die("Error");

	/* Kiểm tra active newsletter */
	$arrCheck = array();
	foreach($config['newsletter'] as $k => $v) $arrCheck[] = $k;

	if(!count($arrCheck) || !in_array($type,$arrCheck)) $func->transfer("Trang không tồn tại", "index.php", false);

	/* Export exactly the records shown on the current management page.
	 * Only types explicitly enabled in config may be exported. */
	if(isset($_GET['export_current']) && $_GET['export_current'] == 1)
	{
		if(!isset($config['newsletter'][$type]['export_excel']) || $config['newsletter'][$type]['export_excel'] !== true)
		{
			$func->transfer("Chức năng xuất Excel chưa được bật cho mục này", "index.php?com=newsletter&act=man&type=".$type."&p=".$curPage, false);
		}
		export_current_page();
	}

	/* Send email */
	if(isset($_POST["listemail"]) && isset($_POST['tieude']) && isset($_POST['noidung']))
	{
		/* Gán giá trị gửi email */
		$emailer->setEmail('title-newsletter',htmlspecialchars($_POST['tieude']));
	    $emailer->setEmail('content-newsletter',htmlspecialchars_decode($_POST['noidung']));

	    /* Nội dung gửi email cho khách hàng */
		$contentCustomer = '
		<table align="center" bgcolor="#dcf0f8" border="0" cellpadding="0" cellspacing="0" style="margin:0;padding:0;background-color:#f2f2f2;width:100%!important;font-family:Arial,Helvetica,sans-serif;font-size:12px;color:#444;line-height:18px" width="100%">
			<tbody>
				<tr>
					<td align="center" style="font-family:Arial,Helvetica,sans-serif;font-size:12px;color:#444;line-height:18px;font-weight:normal" valign="top">
						<table border="0" cellpadding="0" cellspacing="0" style="margin-top:15px" width="600">
							<tbody>
								<tr>
									<td align="center" id="m_-6357629121201466163headerImage" valign="bottom">
										<table cellpadding="0" cellspacing="0" style="border-bottom:3px solid '.$emailer->getEmail('color').';padding-bottom:10px;background-color:#fff" width="100%">
											<tbody>
												<tr>
													<td bgcolor="#FFFFFF" style="padding:0" valign="top" width="100%">
														<div style="color:#fff;background-color:f2f2f2;font-size:11px">&nbsp;</div>
														<table style="width:100%;">
															<tbody>
																<tr>
																	<td>
																		<a href="'.$emailer->getEmail('home').'" style="border:medium none;text-decoration:none;color:#007ed3;margin:0px 0px 0px 20px" target="_blank">'.$emailer->getEmail('logo').'</a>
																	</td>
																	<td style="padding:15px 20px 0 0;text-align:right">'.$emailer->getEmail('social').'</td>
																</tr>
															</tbody>
														</table>
													</td>
												</tr>
											</tbody>
										</table>
									</td>
								</tr>
								<tr style="background:#fff">
									<td align="left" height="auto" style="padding:15px" width="600">
										<table>
											<tbody>
												<tr>
													<td>
														<h1 style="font-size:17px;font-weight:bold;color:#444;padding:0 0 5px 0;margin:0">Kính chào Quý khách</h1>
														<p style="margin:4px 0;font-family:Arial,Helvetica,sans-serif;font-size:12px;color:#444;line-height:18px;font-weight:normal">Thông tin của quý khách đã được tiếp nhận. '.$emailer->getEmail('company:website').' xin gửi các tin tức và thông báo mới nhất từ chúng tôi.</p>
														<h3 style="font-size:13px;font-weight:bold;color:'.$emailer->getEmail('color').';text-transform:uppercase;margin:20px 0 0 0;padding: 0 0 5px;border-bottom:1px solid #ddd">'.$emailer->getEmail('title-newsletter').'</h3>
													</td>
												</tr>
											<tr>
										</tr>
										<tr>
											<td>
											<p style="margin:4px 0;font-family:Arial,Helvetica,sans-serif;font-size:12px;color:#444;line-height:18px;font-weight:normal">'.$emailer->getEmail('content-newsletter').'</p>
											</td>
										</tr>
										<tr>
											<td>
												<p style="font-family:Arial,Helvetica,sans-serif;font-size:12px;color:#444;line-height:18px;font-weight:normal;border:1px '.$emailer->getEmail('color').' dashed;padding:10px;margin-top:15px;list-style-type:none">Bạn cần được hỗ trợ ngay? Chỉ cần gửi mail về <a href="mailto:'.$emailer->getEmail('company:email').'" style="color:'.$emailer->getEmail('color').';text-decoration:none" target="_blank"> <strong>'.$emailer->getEmail('company:email').'</strong> </a>, hoặc gọi về hotline <strong style="color:'.$emailer->getEmail('color').'">'.$emailer->getEmail('company:hotline').'</strong> '.$emailer->getEmail('company:worktime').'. '.$emailer->getEmail('company:website').' luôn sẵn sàng hỗ trợ bạn bất kì lúc nào.</p>
											</td>
										</tr>
										<tr>
											<td>&nbsp;
											<p style="font-family:Arial,Helvetica,sans-serif;font-size:12px;margin:0;padding:0;line-height:18px;color:#444;font-weight:bold">Một lần nữa '.$emailer->getEmail('company:website').' cảm ơn quý khách.</p>
											<p style="font-family:Arial,Helvetica,sans-serif;font-size:12px;color:#444;line-height:18px;font-weight:normal;text-align:right"><strong><a href="'.$emailer->getEmail('home').'" style="color:'.$emailer->getEmail('color').';text-decoration:none;font-size:14px" target="_blank">'.$emailer->getEmail('company').'</a> </strong></p>
											</td>
										</tr>
									</tbody>
								</table>
								</td>
							</tr>
						</tbody>
					</table>
					</td>
				</tr>
				<tr>
					<td align="center">
					<table width="600">
						<tbody>
							<tr>
								<td>
								<p align="left" style="font-family:Arial,Helvetica,sans-serif;font-size:11px;line-height:18px;color:#4b8da5;padding:10px 0;margin:0px;font-weight:normal">Quý khách nhận được email này vì đã liên hệ tại '.$emailer->getEmail('company:website').'.<br>
								Để chắc chắn luôn nhận được email thông báo, phản hồi từ '.$emailer->getEmail('company:website').', quý khách vui lòng thêm địa chỉ <strong><a href="mailto:'.$emailer->getEmail('email').'" target="_blank">'.$emailer->getEmail('email').'</a></strong> vào số địa chỉ (Address Book, Contacts) của hộp email.<br>
								<b>Địa chỉ:</b> '.$emailer->getEmail('company:address').'</p>
								</td>
							</tr>
						</tbody>
					</table>
					</td>
				</tr>
			</tbody>
		</table>';
		
		/* Send email */
		$arrayEmail = array();
		$listemail = explode(",",$_POST['listemail']);
		for($i=0;$i<count($listemail);$i++)
		{
			$id = htmlspecialchars($listemail[$i]);
			$row = $d->rawQueryOne("select id, email, ten from #_newsletter where id = ? and type = ? limit 0,1",array($id,$type));

			if($row['id'])
			{
				$data = array();
				$data['name'] = $row['ten'];
				$data['email'] = $row['email'];
				$arrayEmail["dataEmail".$i] = $data;
			}
		}
		$subject = "Thư phản hồi từ ".$setting['tenvi'];
		$message = $contentCustomer;
		$file = 'file';

		if($emailer->sendEmail("customer", $arrayEmail, $subject, $message, $file))
		{
			$func->transfer("Email đã được gửi thành công.", "index.php?com=newsletter&act=man&type=".$type."&p=".$curPage);
		}
		else
		{
			$func->transfer("Email gửi bị lỗi. Vui lòng thử lại sau", "index.php?com=newsletter&act=man&type=".$type."&p=".$curPage, false);
		}
	}

	switch($act)
	{
		case "man":
			get_items();
			$template = "newsletter/man/items";
			break;

		case "add":
			$template = "newsletter/man/item_add";
			break;

		case "edit":
			get_item();
			$template = "newsletter/man/item_add";
			break;

		case "save":
			save_item();
			break;
			
		case "delete":
			delete_item();
			break;

		default:
			$template = "404";
	}

	/* Get newsletter */
	function get_items()
	{
		global $d, $func, $curPage, $items, $paging, $type;

		$where = "";
		$params = array($type);
		
		if(isset($_REQUEST['keyword']) && trim($_REQUEST['keyword']) != '')
		{
			$like = '%'.trim($_REQUEST['keyword']).'%';
			$where .= " and (ten LIKE ? or email LIKE ? or dienthoai LIKE ? or chude LIKE ?)";
			$params[] = $like;
			$params[] = $like;
			$params[] = $like;
			$params[] = $like;
		}

		$per_page = 10;
		$curPage = max(1, (int)$curPage);
		$startpoint = ($curPage * $per_page) - $per_page;
		$limit = " limit ".$startpoint.",".$per_page;
		$sql = "select * from #_newsletter where type = ? $where order by stt,id desc $limit";
		$items = $d->rawQuery($sql,$params);
		$sqlNum = "select count(*) as 'num' from #_newsletter where type = ? $where order by stt,id desc";
		$count = $d->rawQueryOne($sqlNum,$params);
		$total = $count['num'];
		$url = "index.php?com=newsletter&act=man&type=".$type;
		$paging = $func->pagination($total,$per_page,$curPage,$url);
	}

	function export_current_page()
	{
		global $d, $curPage, $type, $config;

		$per_page = 10;
		$curPage = max(1, (int)$curPage);
		$startpoint = ($curPage * $per_page) - $per_page;
		$where = "";
		$params = array($type);
		if(isset($_GET['keyword']) && trim($_GET['keyword']) != '')
		{
			$like = '%'.trim($_GET['keyword']).'%';
			$where = " and (ten LIKE ? or email LIKE ? or dienthoai LIKE ? or chude LIKE ?)";
			$params[] = $like;
			$params[] = $like;
			$params[] = $like;
			$params[] = $like;
		}

		$rows = $d->rawQuery("select * from #_newsletter where type = ? $where order by stt,id desc limit ".$startpoint.",".$per_page, $params);
		$headers = array('STT', 'Họ tên', 'Điện thoại', 'Email', 'Đơn vị / Trường học', 'Địa chỉ', 'Nội dung cần tư vấn', 'Ngày đăng ký', 'Tình trạng');
		$widths = array(45, 160, 110, 180, 200, 220, 360, 140, 120);
		$exportRows = array();
		foreach($rows as $index => $row)
		{
			$status = 'Chưa xử lý';
			if(isset($config['newsletter'][$type]['tinhtrang'][$row['tinhtrang']])) $status = $config['newsletter'][$type]['tinhtrang'][$row['tinhtrang']];
			$exportRows[] = array(
				$startpoint + $index + 1,
				htmlspecialchars_decode($row['ten'], ENT_QUOTES),
				htmlspecialchars_decode($row['dienthoai'], ENT_QUOTES),
				htmlspecialchars_decode($row['email'], ENT_QUOTES),
				htmlspecialchars_decode($row['chude'], ENT_QUOTES),
				htmlspecialchars_decode($row['diachi'], ENT_QUOTES),
				htmlspecialchars_decode($row['noidung'], ENT_QUOTES),
				$row['ngaytao'] ? date('d/m/Y H:i:s', $row['ngaytao']) : '',
				$status
			);
		}

		/* SpreadsheetML opens natively in Excel and works on PHP 7/8 without the legacy PHPExcel library. */
		$filename = 'dang-ky-tu-van_trang-'.$curPage.'_'.date('d-m-Y_H-i-s').'.xls';
		header('Content-Type: application/vnd.ms-excel; charset=UTF-8');
		header('Content-Disposition: attachment; filename="'.$filename.'"');
		header('Cache-Control: no-store, no-cache, must-revalidate');
		echo '<?xml version="1.0" encoding="UTF-8"?>';
		echo '<?mso-application progid="Excel.Sheet"?>';
		echo '<Workbook xmlns="urn:schemas-microsoft-com:office:spreadsheet" xmlns:ss="urn:schemas-microsoft-com:office:spreadsheet">';
		echo '<Styles><Style ss:ID="Header"><Font ss:Bold="1" ss:Color="#FFFFFF"/><Interior ss:Color="#007BFF" ss:Pattern="Solid"/><Alignment ss:Vertical="Center"/></Style><Style ss:ID="Content"><Alignment ss:Vertical="Top" ss:WrapText="1"/></Style></Styles>';
		echo '<Worksheet ss:Name="Dang ky tu van"><Table>';
		foreach($widths as $width) echo '<Column ss:Width="'.$width.'"/>';
		echo '<Row ss:StyleID="Header">';
		foreach($headers as $header) echo '<Cell><Data ss:Type="String">'.htmlspecialchars($header, ENT_QUOTES | ENT_XML1, 'UTF-8').'</Data></Cell>';
		echo '</Row>';
		foreach($exportRows as $exportRow)
		{
			echo '<Row ss:StyleID="Content">';
			foreach($exportRow as $value) echo '<Cell><Data ss:Type="String">'.htmlspecialchars((string)$value, ENT_QUOTES | ENT_XML1, 'UTF-8').'</Data></Cell>';
			echo '</Row>';
		}
		echo '</Table><WorksheetOptions xmlns="urn:schemas-microsoft-com:office:excel"><FreezePanes/><FrozenNoSplit/><SplitHorizontal>1</SplitHorizontal><TopRowBottomPane>1</TopRowBottomPane><ActivePane>2</ActivePane></WorksheetOptions></Worksheet></Workbook>';
		exit;
	}

	/* Edit newsletter */
	function get_item()
	{
		global $d, $func, $curPage, $item, $type;

		$id = (isset($_GET['id'])) ? htmlspecialchars($_GET['id']) : 0;

		if(!$id) $func->transfer("Không nhận được dữ liệu", "index.php?com=newsletter&act=man&type=".$type."&p=".$curPage, false);
		
		$item = $d->rawQueryOne("select * from #_newsletter where id = ? and type = ? limit 0,1",array($id,$type));

		if(!$item['id']) $func->transfer("Dữ liệu không có thực", "index.php?com=newsletter&act=man&type=".$type."&p=".$curPage, false);

		/* Mở chi tiết → đánh dấu đã đọc (trừ khỏi badge thông báo) */
		if($item['hienthi'] == 0)
		{
			$read = array('hienthi' => 1);
			if(!$item['tinhtrang']) $read['tinhtrang'] = 1; /* Đã xem */
			$d->where('id', $item['id']);
			$d->where('type', $type);
			$d->update('newsletter', $read);
		}
	}

	/* Save newsletter */
	function save_item()
	{
		global $d, $func, $curPage, $config, $type;

		if(empty($_POST)) $func->transfer("Không nhận được dữ liệu", "index.php?com=newsletter&act=man&type=".$type."&p=".$curPage, false);

		/* Post dữ liệu */
		$data = (isset($_POST['data'])) ? $_POST['data'] : null;
		if($data)
		{
			foreach($data as $column => $value)
			{
				$data[$column] = htmlspecialchars($value);
			}

			$data['hienthi'] = (isset($data['tinhtrang'])) ? 1 : 0;
			$data['type'] = $type;
		}

		$id = (isset($_POST['id'])) ? htmlspecialchars($_POST['id']) : 0;

		if($id)
		{
			if(isset($_FILES['file-taptin']))
			{
				$file_name = $func->uploadName($_FILES['file-taptin']["name"]);
				if($taptin = $func->uploadImage("file-taptin", $config['newsletter'][$type]['file_type'],UPLOAD_FILE,$file_name))
				{
					$data['taptin'] = $taptin;
					$row = $d->rawQueryOne("select id, taptin from #_newsletter where id = ? and type = ? limit 0,1",array($id,$type));
					if($row['id']) $func->delete_file(UPLOAD_FILE.$row['taptin']);
				}
			}

			$data['ngaysua'] = time();
			
			$d->where('id', $id);
			$d->where('type', $type);
			if($d->update('newsletter',$data)) $func->redirect("index.php?com=newsletter&act=man&type=".$type."&p=".$curPage);
			else $func->transfer("Cập nhật dữ liệu bị lỗi", "index.php?com=newsletter&act=man&type=".$type."&p=".$curPage, false);
		}
		else
		{
			if(isset($_FILES['file-taptin']))
			{
				$file_name = $func->uploadName($_FILES['file-taptin']["name"]);
				if($taptin = $func->uploadImage("file-taptin", $config['newsletter'][$type]['file_type'],UPLOAD_FILE,$file_name))
				{
					$data['taptin'] = $taptin;
				}
			}

			$data['ngaytao'] = time();

			if($d->insert('newsletter',$data)) $func->redirect("index.php?com=newsletter&act=man&type=".$type."&p=".$curPage);
			else $func->transfer("Lưu dữ liệu bị lỗi", "index.php?com=newsletter&act=man&type=".$type."&p=".$curPage, false);
		}
	}

	/* Delete newsletter */
	function delete_item()
	{
		global $d, $func, $curPage, $type;
		
		$id = (isset($_GET['id'])) ? htmlspecialchars($_GET['id']) : 0;

		if($id)
		{
			$row = $d->rawQueryOne("select id, taptin from #_newsletter where id = ? and type = ? limit 0,1",array($id,$type));

			if($row['id'])
			{
				$func->delete_file(UPLOAD_FILE.$row['taptin']);
				$d->rawQuery("delete from #_newsletter where id = ? and type = ?",array($id,$type));
				$func->redirect("index.php?com=newsletter&act=man&type=".$type."&p=".$curPage);
			}
			else $func->transfer("Xóa dữ liệu bị lỗi", "index.php?com=newsletter&act=man&type=".$type."&p=".$curPage, false);
		}
		elseif(isset($_GET['listid']))
		{
			$listid = explode(",",$_GET['listid']);

			for($i=0;$i<count($listid);$i++)
			{
				$id = htmlspecialchars($listid[$i]);
				$row = $d->rawQueryOne("select id, taptin from #_newsletter where id = ? and type = ? limit 0,1",array($id,$type));

				if($row['id'])
				{
					$func->delete_file(UPLOAD_FILE.$row['taptin']);
					$d->rawQuery("delete from #_newsletter where id = ? and type = ?",array($id,$type));
				}
			}
			
			$func->redirect("index.php?com=newsletter&act=man&type=".$type."&p=".$curPage);
		}
		else $func->transfer("Không nhận được dữ liệu", "index.php?com=newsletter&act=man&type=".$type."&p=".$curPage, false);
	}
?>
