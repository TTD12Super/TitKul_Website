<?php
	if(!defined('SOURCES')) die("Error");

	switch($act)
	{
		case "capnhat":
			get_setting();
			$template = "setting/man/item_add";
			break;
		case "save":
			save_setting();
			break;
			
		default:
			$template = "404";
	}

	/* Get setting */
	function get_setting()
	{
		global $d, $item;

		$item = $d->rawQueryOne("select * from #_setting limit 0,1");
	}

	/* Save setting */
	function save_setting()
	{
		global $func;
		$func->transfer("Thao tác lưu cấu hình website được xử lý qua FastAPI.", "index.php?com=setting&act=capnhat", false);
	}
?>
