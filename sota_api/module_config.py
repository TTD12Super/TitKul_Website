from __future__ import annotations

import copy
from typing import Any

from thumb_service import PRIVATE_THUMB_BUCKETS, PUBLIC_THUMB_BUCKETS


DEFAULT_RASTER_IMG_TYPE = ".jpg|.gif|.png|.jpeg|.gif|.JPG|.PNG|.JPEG|.Png|.GIF"
CASE_STUDY_IMG_TYPE = ".jpg|.gif|.png|.jpeg|.JPG|.PNG|.JPEG|.Png|.GIF"
DEFAULT_DOC_FILE_TYPE = (
    "doc|docx|pdf|rar|zip|ppt|pptx|DOC|DOCX|PDF|RAR|ZIP|PPT|PPTX|xls|jpg|png|gif|JPG|PNG|GIF|xls|XLS"
)

LANGUAGES_CONFIG: dict[str, Any] = {
    "default": "vi",
    "active": {"vi": "Tiếng Việt"},
    "items": [
        {"code": "vi", "label": "Tiếng Việt"},
    ],
}

AUTH_MODEL_CONFIG: dict[str, Any] = {
    "mode": "single_admin",
    "required_role": 3,
    "permission_groups_enabled": False,
}

MEDIA_CONFIG: dict[str, Any] = {
    "thumb_endpoint_template": "/api/media/thumb/{width}x{height}x{zoom}/{bucket}/{filename}",
    "upload_endpoint": "/api/media/upload",
    "list_endpoint": "/api/media",
    "delete_endpoint_template": "/api/media/{bucket}/{filename}",
    "public_thumb_buckets": sorted(PUBLIC_THUMB_BUCKETS),
    "private_thumb_buckets": sorted(PRIVATE_THUMB_BUCKETS),
    "watermark": {
        "config_endpoint": "/api/media/watermark/config",
        "preview_endpoint": "/api/media/watermark/preview",
        "query_values": {
            "product": "watermark",
            "news": "watermark-news",
        },
    },
}

GROUPS_CONFIG: dict[str, dict[str, Any]] = {
    "Nội dung trang chủ": {
        "key": "noi-dung-trang-chu",
        "title": "Nội dung trang chủ",
        "photo": ["slider", "doi-tac"],
        "newsletter": ["dang-ky-tu-van", "dang-ky-tap-huan"],
    },
}

PRODUCT_CONFIG: dict[str, dict[str, Any]] = {
    "san-pham": {
        "title_main": "Sản phẩm",
        "bucket": "product",
        "api_base": "/api/content/product",
        "gallery_api": "/api/galleries",
        "dropdown": False,
        "list": False,
        "qr": False,
        "cat": False,
        "item": False,
        "sub": False,
        "brand": False,
        "mau": False,
        "size": False,
        "doday": False,
        "dvt": False,
        "dungtich": False,
        "price": False,
        "tags": False,
        "danhgia": True,
        "import": False,
        "export": False,
        "view": False,
        "copy": True,
        "copy_image": True,
        "slug": True,
        "check": {"noibat": "Nổi bật"},
        "images": True,
        "show_images": True,
        "ma": True,
        "gia": False,
        "giamoi": False,
        "giakm": False,
        "motangan": False,
        "motangan_cke": False,
        "mota": True,
        "mota_cke": True,
        "noidung": True,
        "noidung_cke": True,
        "seo": True,
        "width": 300,
        "height": 400,
        "thumb": "100x150x1",
        "img_type": DEFAULT_RASTER_IMG_TYPE,
        "gallery": {
            "san-pham": {
                "title_main_photo": "Hình ảnh sản phẩm",
                "title_sub_photo": "Hình ảnh",
                "number_photo": 3,
                "images_photo": True,
                "cart_photo": True,
                "avatar_photo": True,
                "tieude_photo": True,
                "width_photo": 760,
                "height_photo": 540,
                "thumb_photo": "100x100x1",
                "img_type_photo": DEFAULT_RASTER_IMG_TYPE,
            },
            "banner-tinhnang": {
                "title_main_photo": "Banner tính năng",
                "title_sub_photo": "Ảnh nền tính năng",
                "number_photo": 1,
                "images_photo": True,
                "avatar_photo": True,
                "tieude_photo": True,
                "width_photo": 1366,
                "height_photo": 500,
                "thumb_photo": "400x150x1",
                "img_type_photo": DEFAULT_RASTER_IMG_TYPE,
            },
            "video": {
                "title_main_photo": "Video sản phẩm",
                "title_sub_photo": "Video",
                "number_photo": 3,
                "video_photo": True,
                "tieude_photo": True,
            },
        },
        "title_main_list": "Sản phẩm cấp 1",
        "images_list": False,
        "show_images_list": False,
        "slug_list": True,
        "check_list": {"noibat": "Nổi bật"},
        "mota_list": True,
        "mota_cke_list": False,
        "noidung_list": False,
        "noidung_cke_list": False,
        "seo_list": True,
        "width_list": 300,
        "height_list": 300,
        "thumb_list": "100x100x2",
        "img_type_list": DEFAULT_RASTER_IMG_TYPE,
        "title_main_cat": "Sản phẩm cấp 2",
        "images_cat": True,
        "show_images_cat": True,
        "slug_cat": True,
        "check_cat": {},
        "mota_cat": False,
        "mota_cke_cat": False,
        "noidung_cat": True,
        "noidung_cke_cat": True,
        "seo_cat": True,
        "width_cat": 300,
        "height_cat": 200,
        "thumb_cat": "100x100x1",
        "img_type_cat": DEFAULT_RASTER_IMG_TYPE,
        "title_main_item": "Sản phẩm cấp 3",
        "images_item": True,
        "show_images_item": True,
        "slug_item": True,
        "check_item": {},
        "mota_item": False,
        "seo_item": True,
        "width_item": 300,
        "height_item": 200,
        "thumb_item": "100x100x1",
        "img_type_item": DEFAULT_RASTER_IMG_TYPE,
        "title_main_sub": "Sản phẩm cấp 4",
        "images_sub": True,
        "show_images_sub": True,
        "slug_sub": True,
        "check_sub": {"noibat": "Nổi bật"},
        "mota_sub": True,
        "seo_sub": True,
        "width_sub": 300,
        "height_sub": 200,
        "thumb_sub": "100x100x1",
        "img_type_sub": DEFAULT_RASTER_IMG_TYPE,
    },
}

NEWS_CONFIG: dict[str, dict[str, Any]] = {
    "dich-vu": {
        "title_main": "Dịch vụ",
        "bucket": "news",
        "api_base": "/api/content/news",
        "catalog_list_api": "/api/catalog/news_list",
        "gallery_api": "/api/galleries",
        "check": {"noibat": "Nổi bật"},
        "dropdown": True,
        "ai": False,
        "list": True,
        "cat": False,
        "item": False,
        "sub": False,
        "view": True,
        "slug": True,
        "copy": True,
        "copy_image": False,
        "images": True,
        "icon": False,
        "show_images": True,
        "mota": True,
        "mota_cke": False,
        "noidung": True,
        "noidung_cke": True,
        "seo": True,
        "width": 240,
        "height": 200,
        "width_icon": 80,
        "height_icon": 80,
        "thumb": "240x200x1",
        "img_type": DEFAULT_RASTER_IMG_TYPE,
        "gallery": {},
        "title_main_list": "Danh mục cấp 1",
        "images_list": True,
        "show_images_list": False,
        "slug_list": True,
        "check_list": {},
        "gallery_list": {},
        "mota_list": False,
        "mota_cke_list": False,
        "noidung_list": False,
        "noidung_cke_list": False,
        "seo_list": True,
        "width_list": 380,
        "height_list": 270,
        "thumb_list": "100x100x1",
        "img_type_list": DEFAULT_RASTER_IMG_TYPE,
    },
    "tin-tuc": {
        "title_main": "Tin tức",
        "sites": True,
        "bucket": "news",
        "api_base": "/api/content/news",
        "gallery_api": "/api/galleries",
        "check": {"noibat": "Nổi bật"},
        "dropdown": False,
        "list": False,
        "cat": False,
        "item": False,
        "sub": False,
        "view": True,
        "slug": True,
        "copy": True,
        "copy_image": False,
        "bando": False,
        "images": True,
        "show_images": True,
        "mota": True,
        "mota_cke": False,
        "noidung": True,
        "noidung_cke": True,
        "seo": True,
        "width": 240,
        "height": 200,
        "thumb": "240x200x1",
        "img_type": DEFAULT_RASTER_IMG_TYPE,
        "gallery": {
            "tin-tuc": {
                "title_main_photo": "Hình ảnh tin tức",
                "title_sub_photo": "Hình ảnh",
                "number_photo": 3,
                "images_photo": True,
                "cart_photo": True,
                "avatar_photo": True,
                "tieude_photo": True,
                "width_photo": 760,
                "height_photo": 540,
                "thumb_photo": "100x100x1",
                "img_type_photo": DEFAULT_RASTER_IMG_TYPE,
            },
        },
        "title_main_list": "Danh mục cấp 1",
        "images_list": False,
        "show_images_list": False,
        "slug_list": True,
        "check_list": {},
        "gallery_list": {},
        "mota_list": False,
        "mota_cke_list": False,
        "noidung_list": False,
        "noidung_cke_list": False,
        "seo_list": False,
        "width_list": 380,
        "height_list": 270,
        "thumb_list": "100x100x1",
        "img_type_list": DEFAULT_RASTER_IMG_TYPE,
    },
    "chinh-sach": {
        "title_main": "Chính sách",
        "bucket": "news",
        "api_base": "/api/content/news",
        "gallery_api": "/api/galleries",
        "check": {"noibat": "Nổi bật"},
        "dropdown": False,
        "list": False,
        "cat": False,
        "item": False,
        "sub": False,
        "view": True,
        "slug": True,
        "copy": True,
        "copy_image": False,
        "bando": False,
        "images": True,
        "show_images": True,
        "mota": True,
        "mota_cke": False,
        "noidung": True,
        "noidung_cke": True,
        "seo": True,
        "width": 240,
        "height": 200,
        "thumb": "240x200x1",
        "img_type": DEFAULT_RASTER_IMG_TYPE,
        "gallery": {},
    },
    "video": {
        "title_main": "Video",
        "bucket": "news",
        "api_base": "/api/content/news",
        "gallery_api": "/api/galleries",
        "check": {"noibat": "Nổi bật"},
        "dropdown": False,
        "list": False,
        "cat": False,
        "item": False,
        "sub": False,
        "view": True,
        "slug": False,
        "copy": True,
        "copy_image": False,
        "video": True,
        "bando": False,
        "images": False,
        "show_images": False,
        "mota": False,
        "mota_cke": False,
        "noidung": False,
        "noidung_cke": False,
        "seo": False,
        "width": 240,
        "height": 200,
        "thumb": "240x200x1",
        "img_type": DEFAULT_RASTER_IMG_TYPE,
        "gallery": {},
    },
    "tinh-nang": {
        "title_main": "Tính năng nổi bật",
        "bucket": "news",
        "api_base": "/api/content/news",
        "gallery_api": "/api/galleries",
        "check": {"noibat": "Nổi bật"},
        "dropdown": False,
        "list": False,
        "cat": False,
        "item": False,
        "sub": False,
        "view": True,
        "slug": True,
        "copy": True,
        "copy_image": False,
        "images": True,
        "show_images": True,
        "mota": True,
        "mota_cke": False,
        "noidung": True,
        "noidung_cke": True,
        "seo": True,
        "link": True,
        "width": 240,
        "height": 200,
        "thumb": "240x200x1",
        "img_type": DEFAULT_RASTER_IMG_TYPE,
        "gallery": {
            "tinh-nang": {
                "title_main_photo": "Hình ảnh tính năng",
                "title_sub_photo": "Hình ảnh",
                "number_photo": 3,
                "images_photo": True,
                "cart_photo": True,
                "avatar_photo": True,
                "tieude_photo": True,
                "width_photo": 760,
                "height_photo": 540,
                "thumb_photo": "100x100x1",
                "img_type_photo": DEFAULT_RASTER_IMG_TYPE,
            },
            "banner-tinhnang": {
                "title_main_photo": "Banner tính năng",
                "title_sub_photo": "Ảnh nền tính năng",
                "number_photo": 1,
                "images_photo": True,
                "avatar_photo": True,
                "tieude_photo": True,
                "width_photo": 1366,
                "height_photo": 500,
                "thumb_photo": "400x150x1",
                "img_type_photo": DEFAULT_RASTER_IMG_TYPE,
            },
            "video": {
                "title_main_photo": "Video",
                "title_sub_photo": "Video",
                "number_photo": 3,
                "tieude_photo": True,
                "video_photo": True,
                "file_photo": True,
                "file_type_photo": ".mp4|.webm|.mov|.MP4|.WEBM|.MOV",
            },
        },
    },
    "huong-dan": {
        "title_main": "Hướng dẫn sử dụng",
        "bucket": "news",
        "api_base": "/api/content/news",
        "catalog_list_api": "/api/catalog/news_list",
        "gallery_api": "/api/galleries",
        "check": {"noibat": "Nổi bật"},
        "dropdown": True,
        "list": True,
        "cat": False,
        "item": False,
        "sub": False,
        "title_main_list": "Danh mục HDSD",
        "slug_list": True,
        "view": True,
        "slug": True,
        "copy": True,
        "copy_image": False,
        "images": True,
        "show_images": True,
        "mota": True,
        "mota_cke": False,
        "noidung": True,
        "noidung_cke": True,
        "seo": True,
        "width": 240,
        "height": 200,
        "thumb": "240x200x1",
        "img_type": DEFAULT_RASTER_IMG_TYPE,
        "gallery": {
            "huong-dan": {
                "title_main_photo": "HDSchool — Nền tảng HDSD",
                "title_sub_photo": "Card nền tảng (máy tính / mobile / zalo)",
                "number_photo": 3,
                "images_photo": True,
                "avatar_photo": True,
                "tieude_photo": True,
                "video_photo": True,
                "file_photo": True,
                "file_type_photo": ".pdf|.PDF|.doc|.docx|.DOC|.DOCX",
                "width_photo": 64,
                "height_photo": 64,
                "thumb_photo": "64x64x1",
                "img_type_photo": DEFAULT_RASTER_IMG_TYPE,
            },
            "banner-tinhnang": {
                "title_main_photo": "H2School — Phone Mockup",
                "title_sub_photo": "Ảnh screenshot app (hiển thị trong khung điện thoại)",
                "number_photo": 1,
                "images_photo": True,
                "avatar_photo": True,
                "tieude_photo": True,
                "width_photo": 300,
                "height_photo": 600,
                "thumb_photo": "150x300x1",
                "img_type_photo": DEFAULT_RASTER_IMG_TYPE,
            },
            "video": {
                "title_main_photo": "H2School — Tài liệu hướng dẫn",
                "title_sub_photo": "File PDF hoặc link hướng dẫn",
                "number_photo": 3,
                "tieude_photo": True,
                "video_photo": True,
                "file_photo": True,
                "file_type_photo": ".pdf|.PDF|.doc|.docx|.DOC|.DOCX|.mp4|.webm",
            },
        },
    },
    "faq": {
        "title_main": "Câu hỏi thường gặp",
        "bucket": "news",
        "api_base": "/api/content/news",
        "gallery_api": "/api/galleries",
        "check": {"noibat": "Nổi bật"},
        "dropdown": False,
        "list": False,
        "cat": False,
        "item": False,
        "sub": False,
        "view": False,
        "slug": False,
        "copy": True,
        "copy_image": False,
        "bando": False,
        "images": False,
        "show_images": False,
        "mota": False,
        "mota_cke": False,
        "noidung": True,
        "noidung_cke": True,
        "seo": False,
        "width": 0,
        "height": 0,
        "thumb": "",
        "img_type": "",
        "gallery": {},
    },
    "case-study": {
        "title_main": "Case Study",
        "sites": False,
        "bucket": "news",
        "api_base": "/api/content/news",
        "gallery_api": "/api/galleries",
        "check": {"noibat": "Nổi bật"},
        "dropdown": False,
        "list": False,
        "cat": False,
        "item": False,
        "sub": False,
        "view": True,
        "slug": True,
        "copy": True,
        "copy_image": False,
        "images": True,
        "show_images": True,
        "mota": True,
        "mota_cke": False,
        "noidung": True,
        "noidung_cke": True,
        "diachi": True,
        "nghenghiep": True,
        "link": True,
        "seo": True,
        "width": 760,
        "height": 510,
        "thumb": "760x510x1",
        "img_type": CASE_STUDY_IMG_TYPE,
        "gallery": {
            "stats": {
                "title_main_photo": "Số liệu nổi bật",
                "title_sub_photo": "Mỗi dòng = 1 số liệu (tối đa 3 chip)",
                "number_photo": 3,
                "tieude_photo": True,
                "video_photo": True,
                "video_label": "Giá trị số liệu",
            },
            "quote": {
                "title_main_photo": "Trích dẫn nhận xét",
                "title_sub_photo": "Lời nhận xét từ giáo viên / hiệu trưởng",
                "number_photo": 1,
                "tieude_photo": True,
                "video_photo": True,
                "video_label": "Tác giả",
            },
            "case-study": {
                "title_main_photo": "Ảnh minh họa triển khai",
                "title_sub_photo": "Screenshots, ảnh giao diện, ảnh triển khai (tối đa 5)",
                "number_photo": 5,
                "tieude_photo": True,
            },
        },
    },
    "case-study-mamnon": {
        "title_main": "Case Study Mầm non",
        "sites": False,
        "bucket": "news",
        "api_base": "/api/content/case-study-mamnon",
        "gallery_api": "/api/galleries",
        "check": {"noibat": "Nổi bật"},
        "dropdown": False,
        "list": False,
        "cat": False,
        "item": False,
        "sub": False,
        "view": True,
        "slug": True,
        "copy": True,
        "copy_image": False,
        "images": True,
        "show_images": True,
        "mota": True,
        "mota_cke": False,
        "noidung": True,
        "noidung_cke": True,
        "diachi": True,
        "nghenghiep": True,
        "link": True,
        "seo": True,
        "width": 760,
        "height": 510,
        "thumb": "760x510x1",
        "img_type": CASE_STUDY_IMG_TYPE,
        "gallery": {
            "stats": {
                "title_main_photo": "Số liệu nổi bật",
                "title_sub_photo": "Mỗi dòng = 1 số liệu (tối đa 3 chip)",
                "number_photo": 3,
                "tieude_photo": True,
                "video_photo": True,
                "video_label": "Giá trị số liệu",
            },
            "quote": {
                "title_main_photo": "Trích dẫn nhận xét",
                "title_sub_photo": "Lời nhận xét từ giáo viên / hiệu trưởng mầm non",
                "number_photo": 1,
                "tieude_photo": True,
                "video_photo": True,
                "video_label": "Tác giả",
            },
            "case-study": {
                "title_main_photo": "Ảnh minh họa triển khai",
                "title_sub_photo": "Screenshots, ảnh giao diện, ảnh triển khai tại trường mầm non (tối đa 5)",
                "number_photo": 5,
                "tieude_photo": True,
            },
        },
    },
    "case-study-phothong": {
        "title_main": "Case Study Phổ thông",
        "sites": False,
        "bucket": "news",
        "api_base": "/api/content/case-study-phothong",
        "gallery_api": "/api/galleries",
        "check": {"noibat": "Nổi bật"},
        "dropdown": False,
        "list": False,
        "cat": False,
        "item": False,
        "sub": False,
        "view": True,
        "slug": True,
        "copy": True,
        "copy_image": False,
        "images": True,
        "show_images": True,
        "mota": True,
        "mota_cke": False,
        "noidung": True,
        "noidung_cke": True,
        "diachi": True,
        "nghenghiep": True,
        "link": True,
        "seo": True,
        "width": 760,
        "height": 510,
        "thumb": "760x510x1",
        "img_type": CASE_STUDY_IMG_TYPE,
        "gallery": {
            "stats": {
                "title_main_photo": "Số liệu nổi bật",
                "title_sub_photo": "Mỗi dòng = 1 số liệu (tối đa 3 chip)",
                "number_photo": 3,
                "tieude_photo": True,
                "video_photo": True,
                "video_label": "Giá trị số liệu",
            },
            "quote": {
                "title_main_photo": "Trích dẫn nhận xét",
                "title_sub_photo": "Lời nhận xét từ giáo viên / hiệu trưởng phổ thông",
                "number_photo": 1,
                "tieude_photo": True,
                "video_photo": True,
                "video_label": "Tác giả",
            },
            "case-study": {
                "title_main_photo": "Ảnh minh họa triển khai",
                "title_sub_photo": "Screenshots, ảnh giao diện, ảnh triển khai tại trường phổ thông (tối đa 5)",
                "number_photo": 5,
                "tieude_photo": True,
            },
        },
    },
}

# ---------------------------------------------------------------------------
# Dedicated per-website user-guide (HDSD) collections. Each row lives in
# `table_news` with its own `type`, and the public websites render it with
# their own design. Column mapping (no schema change):
#   diachi     -> product key       nghenghiep -> audience label
#   link       -> external URL      video      -> uploaded file in upload/file
# ---------------------------------------------------------------------------
GUIDE_AUDIENCES: list[str] = [
    "Ban Giám Hiệu",
    "Giáo viên",
    "Phụ huynh",
    "Học sinh",
    "Giáo viên & Phụ huynh",
    "Tài liệu chung",
]
GUIDE_PRODUCT_LABELS: dict[str, str] = {
    "website": "Website Quản Lý Trường Học",
    "miniapp": "TITKUL Zalo MiniApp",
    "h2school": "Ứng dụng H2School",
    "hdschool": "Ứng dụng HDSchool",
}
GUIDE_SITE_TYPES: dict[str, dict[str, Any]] = {
    "guide-main": {"site": "main", "title": "HDSD Web chính", "products": ["website", "miniapp", "hdschool", "h2school"]},
    "guide-mamnon": {"site": "mamnon", "title": "HDSD Mầm non", "products": ["website", "miniapp", "h2school"]},
    "guide-phothong": {"site": "phothong", "title": "HDSD Phổ thông", "products": ["website", "miniapp", "hdschool"]},
}


def _guide_config(type_key: str) -> dict[str, Any]:
    meta = GUIDE_SITE_TYPES[type_key]
    return {
        "title_main": meta["title"],
        "sites": False,
        "guide": True,
        "guide_site": meta["site"],
        "guide_products": [{"key": k, "label": GUIDE_PRODUCT_LABELS[k]} for k in meta["products"]],
        "guide_audiences": list(GUIDE_AUDIENCES),
        "bucket": "news",
        "file_bucket": "file",
        "api_base": "/api/content/news",
        "check": {},
        "dropdown": False,
        "list": False,
        "cat": False,
        "item": False,
        "sub": False,
        "view": False,
        "slug": False,
        "copy": True,
        "copy_image": False,
        "images": True,
        "show_images": True,
        "mota": True,
        "mota_cke": False,
        "noidung": False,
        "noidung_cke": False,
        "seo": False,
        "width": 480,
        "height": 320,
        "thumb": "480x320x1",
        "img_type": DEFAULT_RASTER_IMG_TYPE,
        "gallery": {},
    }


for _guide_type in GUIDE_SITE_TYPES:
    NEWS_CONFIG[_guide_type] = _guide_config(_guide_type)


STATIC_CONFIG: dict[str, dict[str, Any]] = {
    "gioi-thieu": {
        "title_main": "Giới thiệu",
        "bucket": "news",
        "file_bucket": "file",
        "api_base": "/api/content/singleton/static",
        "images": True,
        "images2": False,
        "file": False,
        "tieude": True,
        "mota": True,
        "mota_cke": True,
        "noidung": True,
        "noidung_cke": True,
        "seo": False,
        "video": False,
        "width": 465,
        "height": 315,
        "width1": 440,
        "height1": 325,
        "img_type": DEFAULT_RASTER_IMG_TYPE,
        "file_type": DEFAULT_DOC_FILE_TYPE,
    },
    "lienhe": {
        "title_main": "Liên hệ",
        "bucket": "news",
        "file_bucket": "file",
        "api_base": "/api/content/singleton/static",
        "images": False,
        "file": False,
        "tieude": False,
        "mota": False,
        "mota_cke": False,
        "noidung": True,
        "noidung_cke": True,
        "seo": False,
        "video": False,
    },
    "footer": {
        "title_main": "Footer",
        "bucket": "news",
        "file_bucket": "file",
        "api_base": "/api/content/singleton/static",
        "images": False,
        "file": False,
        "tieude": True,
        "mota": False,
        "mota_cke": False,
        "noidung": True,
        "noidung_cke": True,
        "seo": False,
        "video": False,
    },
    "van-ban-phap-ly": {
        "title_main": "Văn bản pháp lý",
        "bucket": "news",
        "file_bucket": "file",
        "api_base": "/api/content/singleton/static",
        "images": False,
        "file": False,
        "tieude": True,
        "mota": False,
        "mota_cke": False,
        "noidung": True,
        "noidung_cke": True,
        "seo": False,
        "video": False,
    },
}

SEOPAGE_CONFIG: dict[str, Any] = {
    "bucket": "seopage",
    "api_base": "/api/content/singleton/seopage",
    "width": 300,
    "height": 200,
    "thumb": "300x200x1",
    "img_type": DEFAULT_RASTER_IMG_TYPE,
    "pages": {
        "gioi-thieu": "Giới thiệu",
        "san-pham": "Sản phẩm",
        "tinh-nang": "Tính năng nổi bật",
        "huong-dan": "Hướng dẫn sử dụng",
        "tin-tuc": "Tin tức",
        "van-ban-phap-ly": "Văn bản pháp lý",
        "lien-he": "Liên hệ",
    },
}

PHOTO_STATIC_CONFIG: dict[str, dict[str, Any]] = {
    "favicon": {
        "title_main": "Favicon",
        "bucket": "photo",
        "api_base": "/api/photos/static",
        "images": True,
        "background": False,
        "watermark": False,
        "watermark-advanced": False,
        "tieude": False,
        "link": False,
        "mota": False,
        "width": 48,
        "height": 48,
        "thumb": "48x48x2",
        "img_type": DEFAULT_RASTER_IMG_TYPE,
    },
    "logo": {
        "title_main": "Logo",
        "bucket": "photo",
        "api_base": "/api/photos/static",
        "images": True,
        "background": False,
        "watermark": False,
        "watermark-advanced": False,
        "tieude": False,
        "link": False,
        "mota": False,
        "width": 222,
        "height": 200,
        "thumb": "222x200x2",
        "img_type": DEFAULT_RASTER_IMG_TYPE,
    },
    "banner": {
        "title_main": "Banner",
        "bucket": "photo",
        "api_base": "/api/photos/static",
        "images": True,
        "background": False,
        "watermark": False,
        "watermark-advanced": False,
        "tieude": False,
        "link": False,
        "mota": False,
        "width": 1472,
        "height": 170,
        "thumb": "505x100x2",
        "img_type": DEFAULT_RASTER_IMG_TYPE,
    },
    "background-footer": {
        "title_main": "Background footer",
        "bucket": "photo",
        "api_base": "/api/photos/static",
        "images": True,
        "background": True,
        "watermark": False,
        "watermark-advanced": False,
        "tieude": False,
        "link": False,
        "mota": False,
        "width": 1366,
        "height": 350,
        "thumb": "1366x350x1",
        "img_type": DEFAULT_RASTER_IMG_TYPE,
    },
    "background-tuvan": {
        "title_main": "Background đăng ký",
        "bucket": "photo",
        "api_base": "/api/photos/static",
        "images": True,
        "background": True,
        "watermark": False,
        "watermark-advanced": False,
        "tieude": False,
        "link": False,
        "mota": False,
        "width": 1366,
        "height": 350,
        "thumb": "1366x350x1",
        "img_type": DEFAULT_RASTER_IMG_TYPE,
    },
}

PHOTO_MULTI_SELECT_OPTIONS: dict[str, str] = {
    "hdschool": "HDSchool",
    "h2school": "H2School",
    "zalo-mini-app": "Zalo Mini App",
}

PHOTO_MULTI_CONFIG: dict[str, dict[str, Any]] = {
    "slider": {
        "title_main_photo": "Slideshow",
        "bucket": "photo",
        "api_base": "/api/photos",
        "number_photo": 1,
        "images_photo": True,
        "avatar_photo": True,
        "link_photo": True,
        "tieude_photo": True,
        "mota_photo": True,
        "noidung_photo": False,
        "width_photo": 1920,
        "height_photo": 800,
        "thumb_photo": "640x266x1",
        "img_type_photo": DEFAULT_RASTER_IMG_TYPE,
    },
    "mxh": {
        "title_main_photo": "Mạng xã hội",
        "bucket": "photo",
        "api_base": "/api/photos",
        "number_photo": 1,
        "images_photo": True,
        "avatar_photo": True,
        "link_photo": True,
        "tieude_photo": True,
        "mota_photo": False,
        "noidung_photo": False,
        "width_photo": 30,
        "height_photo": 30,
        "thumb_photo": "30x30x2",
        "img_type_photo": DEFAULT_RASTER_IMG_TYPE,
    },
    "tieu-chi": {
        "title_main_photo": "Tiêu chí",
        "bucket": "photo",
        "api_base": "/api/photos",
        "number_photo": 1,
        "images_photo": True,
        "avatar_photo": True,
        "link_photo": True,
        "tieude_photo": True,
        "mota_photo": False,
        "noidung_photo": False,
        "width_photo": 30,
        "height_photo": 30,
        "thumb_photo": "30x30x2",
        "img_type_photo": DEFAULT_RASTER_IMG_TYPE,
    },
    "doi-tac": {
        "title_main_photo": "Trường tiêu biểu",
        "bucket": "photo",
        "api_base": "/api/photos",
        "number_photo": 1,
        "images_photo": True,
        "avatar_photo": True,
        "link_photo": True,
        "tieude_photo": True,
        "mota_photo": False,
        "noidung_photo": False,
        "width_photo": 55,
        "height_photo": 55,
        "thumb_photo": "55x55x2",
        "img_type_photo": DEFAULT_RASTER_IMG_TYPE,
    },
    "chuc-nang": {
        "title_main_photo": "Chức năng SP",
        "bucket": "photo",
        "api_base": "/api/photos",
        "number_photo": 1,
        "images_photo": True,
        "avatar_photo": True,
        "link_photo": False,
        "select_photo": PHOTO_MULTI_SELECT_OPTIONS,
        "select_label": "Sản phẩm",
        "tieude_photo": True,
        "mota_photo": True,
        "noidung_photo": False,
        "width_photo": 80,
        "height_photo": 80,
        "thumb_photo": "80x80x2",
        "img_type_photo": DEFAULT_RASTER_IMG_TYPE,
    },
    "tinh-nang-sp": {
        "title_main_photo": "Tính năng nổi bật SP",
        "bucket": "photo",
        "api_base": "/api/photos",
        "number_photo": 1,
        "images_photo": True,
        "avatar_photo": True,
        "link_photo": False,
        "select_photo": PHOTO_MULTI_SELECT_OPTIONS,
        "select_label": "Sản phẩm",
        "tieude_photo": True,
        "mota_photo": False,
        "noidung_photo": False,
        "width_photo": 80,
        "height_photo": 80,
        "thumb_photo": "80x80x2",
        "img_type_photo": DEFAULT_RASTER_IMG_TYPE,
    },
    "loi-ich": {
        "title_main_photo": "Lợi ích SP",
        "bucket": "photo",
        "api_base": "/api/photos",
        "number_photo": 1,
        "images_photo": True,
        "avatar_photo": True,
        "link_photo": False,
        "select_photo": PHOTO_MULTI_SELECT_OPTIONS,
        "select_label": "Sản phẩm",
        "tieude_photo": True,
        "mota_photo": True,
        "noidung_photo": False,
        "width_photo": 80,
        "height_photo": 80,
        "thumb_photo": "80x80x2",
        "img_type_photo": DEFAULT_RASTER_IMG_TYPE,
    },
}

INBOX_CONFIG: dict[str, Any] = {
    "contact": {
        "api_base": "/api/inbox/contact",
        "file_bucket": "file",
        "default_type": "contact",
        "types": {
            "contact": {
                "title_main": "Liên hệ",
                "file": True,
                "ten": True,
                "dienthoai": True,
                "email": True,
                "diachi": True,
                "tieude": True,
                "noidung": True,
                "ghichu": True,
            },
        },
    },
    "newsletter": {
        "api_base": "/api/inbox/newsletter",
        "send_email_endpoint": "/api/inbox/newsletter/send-email",
        "export_excel_endpoint": "/api/exports/newsletter.xlsx",
        "acknowledge_endpoint_template": "/api/inbox/newsletter/{record_id}/acknowledge",
        "file_bucket": "file",
        "types": {
            "newsletter": {
                "title_main": "Đăng ký nhận tin",
                "file": False,
                "email": True,
                "guiemail": True,
                "ten": True,
                "dienthoai": True,
                "diachi": False,
                "chude": False,
                "noidung": False,
                "ghichu": False,
                "tinhtrang": {"1": "Đã xem", "2": "Đã liên hệ", "3": "Đã thông báo"},
                "showten": True,
                "showdienthoai": True,
                "showngaytao": True,
                "export_excel": False,
                "file_type": DEFAULT_DOC_FILE_TYPE,
            },
            "dang-ky-tu-van": {
                "title_main": "Đăng ký tư vấn",
                "file": False,
                "email": True,
                "guiemail": False,
                "ten": True,
                "dienthoai": True,
                "diachi": True,
                "chude": True,
                "chude_label": "Đơn vị / Trường học",
                "noidung": True,
                "ghichu": False,
                "tinhtrang": {"1": "Đã xem", "2": "Đã liên hệ", "3": "Đã tư vấn"},
                "showten": True,
                "showdienthoai": True,
                "showngaytao": True,
                "export_excel": True,
                "file_type": DEFAULT_DOC_FILE_TYPE,
            },
            "dang-ky-tap-huan": {
                "title_main": "Đăng ký tập huấn",
                "file": False,
                "email": False,
                "guiemail": False,
                "ten": True,
                "dienthoai": True,
                "diachi": True,
                "chude": True,
                "chude_label": "Đơn vị / Trường học",
                "noidung": True,
                "ghichu": False,
                "tinhtrang": {"1": "Đã xem", "2": "Đã liên hệ", "3": "Đã tập huấn"},
                "showten": True,
                "showdienthoai": True,
                "showngaytao": True,
                "export_excel": True,
                "file_type": DEFAULT_DOC_FILE_TYPE,
            },
        },
    },
}

SETTING_CONFIG: dict[str, Any] = {
    "title_main": "Cài đặt cấu hình",
    "api_base": "/api/content/singleton/setting",
    "core_fields": ["tenvi", "mastertool", "headjs", "bodyjs", "analytics"],
    "fields": {
        "diachi": True,
        "dienthoai": True,
        "hotline": True,
        "zalo": True,
        "oaidzalo": False,
        "copyright": True,
        "email": True,
        "website": False,
        "fanpage": True,
        "youtube": True,
        "tiktok": False,
        "toado": True,
        "slogan": False,
        "toado_iframe": True,
        "mausac": False,
    },
}

PLACES_CONFIG: dict[str, Any] = {
    "active": True,
    "placesship": True,
    "lookup_endpoint": "/api/admin/places",
    "levels": {
        "city": {
            "title_main": "Tỉnh thành",
            "level": 0,
            "api_base": "/api/resources/city",
        },
        "district": {
            "title_main": "Quận huyện",
            "level": 1,
            "parent": "city",
            "parent_field": "id_city",
            "api_base": "/api/resources/district",
        },
        "wards": {
            "title_main": "Phường xã",
            "level": 2,
            "parent": "district",
            "parent_field": "id_district",
            "shipping_fee": True,
            "api_base": "/api/resources/wards",
        },
        "street": {
            "title_main": "Đường",
            "level": 3,
            "parent": "wards",
            "parent_field": "id_wards",
            "api_base": "/api/resources/street",
        },
    },
}

ORDERS_CONFIG: dict[str, Any] = {
    "active": True,
    "search": True,
    "excel": True,
    "excelall": True,
    "word": False,
    "wordall": False,
    "thumb": "100x100x1",
    "api_base": "/api/orders",
    "export_excel_endpoint": "/api/exports/orders.xlsx",
}

ONESIGNAL_CONFIG: dict[str, Any] = {
    "active": True,
    "bucket": "sync",
    "api_base": "/api/resources/pushonesignal",
    "settings_endpoint": "/api/admin/onesignal-settings",
    "send_endpoint_template": "/api/admin/onesignal/{record_id}/send",
}

SOCIAL_CONFIG: dict[str, Any] = {
    "active": True,
    "bucket": "social",
    "platforms": ["zalo_personal", "zalo_oa", "facebook_page", "tiktok"],
    "capabilities_endpoint": "/api/admin/social/capabilities",
    "accounts_endpoint": "/api/admin/social/accounts",
    "account_disconnect_endpoint_template": "/api/admin/social/accounts/{account_id}",
    "account_refresh_endpoint_template": "/api/admin/social/accounts/{account_id}/refresh-capabilities",
    "account_remote_posts_endpoint_template": "/api/admin/social/accounts/{account_id}/remote-posts",
    "account_creator_info_endpoint_template": "/api/admin/social/accounts/{account_id}/creator-info",
    "oauth_start_endpoint_template": "/api/admin/social/oauth/{platform}/start",
    "oauth_callback_endpoint_template": "/api/social/oauth/{platform}/callback",
    "tiktok_webhook_endpoint": "/api/social/webhooks/tiktok",
    "public_signed_media_endpoint_template": "/api/social/media/{token}/{bucket}/{filename}",
    "posts_endpoint": "/api/admin/social/posts",
    "post_detail_endpoint_template": "/api/admin/social/posts/{post_id}",
    "post_targets_endpoint_template": "/api/admin/social/posts/{post_id}/targets",
    "post_generate_copy_endpoint_template": "/api/admin/social/posts/{post_id}/generate-copy",
    "post_generate_image_endpoint_template": "/api/admin/social/posts/{post_id}/generate-image",
    "post_schedule_endpoint_template": "/api/admin/social/posts/{post_id}/schedule",
    "target_detail_endpoint_template": "/api/admin/social/targets/{target_id}",
    "target_publish_endpoint_template": "/api/admin/social/targets/{target_id}/publish",
    "target_edit_endpoint_template": "/api/admin/social/targets/{target_id}/edit",
    "target_sync_status_endpoint_template": "/api/admin/social/targets/{target_id}/sync-status",
    "target_retry_endpoint_template": "/api/admin/social/targets/{target_id}/retry",
    "target_delete_endpoint_template": "/api/admin/social/targets/{target_id}/delete",
    "target_share_package_create_endpoint_template": "/api/admin/social/targets/{target_id}/share-package",
    "target_share_packages_list_endpoint_template": "/api/admin/social/targets/{target_id}/share-packages",
    "target_mark_manually_shared_endpoint_template": "/api/admin/social/targets/{target_id}/mark-manually-shared",
    "share_package_revoke_endpoint_template": "/api/admin/social/share-packages/{package_id}/revoke",
    "share_package_delete_endpoint_template": "/api/admin/social/share-packages/{package_id}",
    "job_detail_endpoint_template": "/api/admin/social/jobs/{job_id}",
    "job_cancel_endpoint_template": "/api/admin/social/jobs/{job_id}/cancel",
    "publications_endpoint": "/api/admin/social/publications",
}

USERS_CONFIG: dict[str, Any] = {
    "active": True,
    "admin": True,
    "visitor": True,
    "single_admin_role": 3,
    "bucket": "user",
    "admin_accounts_api": "/api/admin/accounts/user",
    "member_accounts_api": "/api/admin/accounts/member",
    "profile_api": "/api/auth/profile",
    "change_password_api": "/api/auth/change-password",
}

INTEGRATIONS_CONFIG: dict[str, Any] = {
    "dashboard": {
        "summary_endpoint": "/api/admin/dashboard",
        "visits_chart_endpoint": "/api/admin/statistics/visits",
        "notifications_endpoint": "/api/admin/notifications",
    },
    "ai": {
        "settings_endpoint": "/api/admin/ai-settings",
        "models_endpoint": "/api/ai/models",
        "generate_endpoint": "/api/ai/generate",
    },
    "smtp": {
        "settings_endpoint": "/api/admin/smtp-settings",
        "batch_send_endpoint": "/api/inbox/newsletter/send-email",
    },
    "qr": {
        "endpoint_template": "/api/admin/qr/{target}.png",
        "targets": ["phieu-dang-ky", "dang-ky-tap-huan"],
    },
    "watermark": {
        "config_endpoint": "/api/media/watermark/config",
        "preview_endpoint": "/api/media/watermark/preview",
        "types": ["watermark", "watermark-news"],
    },
    "sitemap": {
        "generate_endpoint": "/api/admin/sitemap",
        "xml_endpoint": "/api/admin/sitemap.xml",
    },
    "cache": {
        "clear_endpoint": "/api/admin/cache/clear",
    },
    "elfinder": {
        "connector_endpoint": "/api/elfinder",
    },
    "social": SOCIAL_CONFIG,
    "admin_helpers": {
        "status_toggle_endpoint": "/api/admin/status",
        "stt_update_endpoint": "/api/admin/stt",
        "categories_endpoint": "/api/admin/categories",
        "places_endpoint": "/api/admin/places",
        "slug_check_endpoint": "/api/admin/slug-check",
    },
}


def _build_sidebar(runtime_flags: dict[str, Any]) -> list[dict[str, Any]]:
    disabled_photo: set[str] = set()
    disabled_photo_static: set[str] = set()
    disabled_newsletter: set[str] = set()
    disabled_product: set[str] = set()
    disabled_news: set[str] = set()
    disabled_static: set[str] = set()

    sidebar: list[dict[str, Any]] = [
        {
            "key": "dashboard",
            "label": "Bảng điều khiển",
            "kind": "link",
            "module": "dashboard",
            "api": "/api/admin/dashboard",
        }
    ]

    # 1. Menu Groups ($config['group']) — marks grouped items in disabled sets to prevent sidebar duplication
    for group_title, group_cfg in GROUPS_CONFIG.items():
        group_children: list[dict[str, Any]] = []
        for nl_type in group_cfg.get("newsletter", []):
            if nl_type in INBOX_CONFIG["newsletter"]["types"]:
                disabled_newsletter.add(nl_type)
                nl_meta = INBOX_CONFIG["newsletter"]["types"][nl_type]
                group_children.append({
                    "key": f"newsletter:{nl_type}",
                    "label": nl_meta["title_main"],
                    "kind": "link",
                    "module": "newsletter",
                    "type": nl_type,
                    "api": f"/api/inbox/newsletter?type={nl_type}",
                })
        for ph_type in group_cfg.get("photo", []):
            if ph_type in PHOTO_MULTI_CONFIG:
                disabled_photo.add(ph_type)
                ph_meta = PHOTO_MULTI_CONFIG[ph_type]
                group_children.append({
                    "key": f"photo_multi:{ph_type}",
                    "label": ph_meta["title_main_photo"],
                    "kind": "link",
                    "module": "photo_multi",
                    "type": ph_type,
                    "api": f"/api/photos?type={ph_type}",
                })
        for ps_type in group_cfg.get("photo_static", []):
            if ps_type in PHOTO_STATIC_CONFIG:
                disabled_photo_static.add(ps_type)
                ps_meta = PHOTO_STATIC_CONFIG[ps_type]
                group_children.append({
                    "key": f"photo_static:{ps_type}",
                    "label": ps_meta["title_main"],
                    "kind": "link",
                    "module": "photo_static",
                    "type": ps_type,
                    "api": f"/api/photos/static/{ps_type}",
                })
        if group_children:
            sidebar.append({
                "key": f"group:{group_cfg['key']}",
                "label": group_title,
                "kind": "group",
                "module": "group",
                "children": group_children,
            })

    # 2. Product modules
    for prod_type, prod_meta in PRODUCT_CONFIG.items():
        if prod_type in disabled_product:
            continue
        prod_children: list[dict[str, Any]] = []
        for level_key, res_name, default_label in (
            ("list", "product_list", "Danh mục cấp 1"),
            ("cat", "product_cat", "Danh mục cấp 2"),
            ("item", "product_item", "Danh mục cấp 3"),
            ("sub", "product_sub", "Danh mục cấp 4"),
        ):
            if prod_meta.get(level_key):
                prod_children.append({
                    "key": f"{res_name}:{prod_type}",
                    "label": prod_meta.get(f"title_main_{level_key}", default_label),
                    "kind": "link",
                    "module": res_name,
                    "type": prod_type,
                    "api": f"/api/catalog/{res_name}?type={prod_type}",
                })
        prod_children.append({
            "key": f"product_items:{prod_type}",
            "label": prod_meta["title_main"],
            "kind": "link",
            "module": "product",
            "type": prod_type,
            "api": f"/api/content/product?type={prod_type}",
        })
        if prod_meta.get("import") or runtime_flags.get("product_import_enabled"):
            prod_children.append({
                "key": f"product_import:{prod_type}",
                "label": "Import",
                "kind": "link",
                "module": "product_import",
                "type": prod_type,
                "api": f"/api/import/products.xlsx?type={prod_type}",
            })
        if prod_meta.get("export") or runtime_flags.get("product_export_enabled"):
            prod_children.append({
                "key": f"product_export:{prod_type}",
                "label": "Export",
                "kind": "link",
                "module": "product_export",
                "type": prod_type,
                "api": f"/api/exports/products.xlsx?type={prod_type}",
            })
        sidebar.append({
            "key": f"product:{prod_type}",
            "label": f"Quản lý {prod_meta['title_main']}",
            "kind": "group",
            "module": "product",
            "type": prod_type,
            "children": prod_children,
        })

    # 3. Hierarchical News modules (dropdown == True)
    for news_type, news_meta in NEWS_CONFIG.items():
        if news_type in disabled_news or not news_meta.get("dropdown"):
            continue
        news_children: list[dict[str, Any]] = []
        for level_key, res_name, default_label in (
            ("list", "news_list", "Danh mục cấp 1"),
            ("cat", "news_cat", "Danh mục cấp 2"),
            ("item", "news_item", "Danh mục cấp 3"),
            ("sub", "news_sub", "Danh mục cấp 4"),
        ):
            if news_meta.get(level_key):
                news_children.append({
                    "key": f"{res_name}:{news_type}",
                    "label": news_meta.get(f"title_main_{level_key}", default_label),
                    "kind": "link",
                    "module": res_name,
                    "type": news_type,
                    "api": f"/api/catalog/{res_name}?type={news_type}",
                })
        news_children.append({
            "key": f"news_items:{news_type}",
            "label": news_meta["title_main"],
            "kind": "link",
            "module": "news",
            "type": news_type,
            "api": f"/api/content/news?type={news_type}",
        })
        sidebar.append({
            "key": f"news:{news_type}",
            "label": f"Quản lý {news_meta['title_main']}",
            "kind": "group",
            "module": "news",
            "type": news_type,
            "children": news_children,
        })

    # 4. Flat News modules (dropdown == False)
    flat_news_children = [
        {
            "key": f"news:{news_type}",
            "label": news_meta["title_main"],
            "kind": "link",
            "module": "news",
            "type": news_type,
            "api": (
                f"/api/content/news?type={news_type}"
                if news_meta.get("api_base") == "/api/content/news"
                else news_meta.get("api_base", f"/api/content/news?type={news_type}")
            ),
        }
        for news_type, news_meta in NEWS_CONFIG.items()
        if news_type not in disabled_news and not news_meta.get("dropdown")
    ]
    if flat_news_children:
        sidebar.append({
            "key": "news_flat",
            "label": "Quản lý bài viết",
            "kind": "group",
            "module": "news",
            "children": flat_news_children,
        })

    # 5. Orders
    if ORDERS_CONFIG.get("active"):
        sidebar.append({
            "key": "orders",
            "label": "Quản lý đơn hàng",
            "kind": "link",
            "module": "orders",
            "api": "/api/orders",
        })

    # 6. Remaining Newsletter & Contact Inbox (excluding grouped newsletter types)
    inbox_children: list[dict[str, Any]] = [
        {
            "key": f"newsletter:{nl_type}",
            "label": nl_meta["title_main"],
            "kind": "link",
            "module": "newsletter",
            "type": nl_type,
            "api": f"/api/inbox/newsletter?type={nl_type}",
        }
        for nl_type, nl_meta in INBOX_CONFIG["newsletter"]["types"].items()
        if nl_type not in disabled_newsletter
    ]
    for ct_type, ct_meta in INBOX_CONFIG["contact"]["types"].items():
        inbox_children.append({
            "key": f"contact:{ct_type}",
            "label": ct_meta["title_main"],
            "kind": "link",
            "module": "contact",
            "type": ct_type,
            "api": f"/api/inbox/contact?type={ct_type}",
        })
    if inbox_children:
        sidebar.append({
            "key": "inbox",
            "label": "Quản lý nhận tin",
            "kind": "group",
            "module": "inbox",
            "children": inbox_children,
        })

    # 7. Static singleton pages
    static_children = [
        {
            "key": f"static:{st_type}",
            "label": st_meta["title_main"],
            "kind": "link",
            "module": "static",
            "type": st_type,
            "api": f"/api/content/singleton/static?type={st_type}",
        }
        for st_type, st_meta in STATIC_CONFIG.items()
        if st_type not in disabled_static
    ]
    if static_children:
        sidebar.append({
            "key": "static",
            "label": "Quản lý trang tĩnh",
            "kind": "group",
            "module": "static",
            "children": static_children,
        })

    # 8. Photos (photo_static + remaining ungrouped photo_multi)
    photo_children: list[dict[str, Any]] = []
    for ps_type, ps_meta in PHOTO_STATIC_CONFIG.items():
        if ps_type not in disabled_photo_static:
            photo_children.append({
                "key": f"photo_static:{ps_type}",
                "label": ps_meta["title_main"],
                "kind": "link",
                "module": "photo_static",
                "type": ps_type,
                "api": f"/api/photos/static/{ps_type}",
            })
    for pm_type, pm_meta in PHOTO_MULTI_CONFIG.items():
        if pm_type not in disabled_photo:
            photo_children.append({
                "key": f"photo_multi:{pm_type}",
                "label": pm_meta["title_main_photo"],
                "kind": "link",
                "module": "photo_multi",
                "type": pm_type,
                "api": f"/api/photos?type={pm_type}",
            })
    if photo_children:
        sidebar.append({
            "key": "photo",
            "label": "Quản lý hình ảnh",
            "kind": "group",
            "module": "photo",
            "children": photo_children,
        })

    # 9. Places
    if PLACES_CONFIG.get("active"):
        places_children = [
            {
                "key": f"places:{lvl_key}",
                "label": lvl_meta["title_main"],
                "kind": "link",
                "module": "places",
                "type": lvl_key,
                "api": lvl_meta["api_base"],
            }
            for lvl_key, lvl_meta in PLACES_CONFIG["levels"].items()
        ]
        sidebar.append({
            "key": "places",
            "label": "Quản lý địa điểm",
            "kind": "group",
            "module": "places",
            "children": places_children,
        })

    # 13. Single-Admin Account & Member Management (role == 3, no permission_group)
    account_children: list[dict[str, Any]] = [
        {
            "key": "account:profile",
            "label": "Thông tin admin",
            "kind": "link",
            "module": "profile",
            "api": "/api/auth/profile",
        },
        {
            "key": "account:change_password",
            "label": "Đổi mật khẩu",
            "kind": "link",
            "module": "change_password",
            "api": "/api/auth/change-password",
        },
    ]
    if USERS_CONFIG.get("admin"):
        account_children.append({
            "key": "account:admin_users",
            "label": "Tài khoản admin",
            "kind": "link",
            "module": "users",
            "type": "user",
            "api": "/api/admin/accounts/user",
        })
    if USERS_CONFIG.get("visitor"):
        account_children.append({
            "key": "account:members",
            "label": "Tài khoản khách",
            "kind": "link",
            "module": "users",
            "type": "member",
            "api": "/api/admin/accounts/member",
        })
    sidebar.append({
        "key": "account",
        "label": "Tài khoản admin",
        "kind": "group",
        "module": "users",
        "children": account_children,
    })

    # 10. OneSignal Push Notifications
    if ONESIGNAL_CONFIG.get("active"):
        sidebar.append({
            "key": "onesignal",
            "label": "Quản lý thông báo đẩy",
            "kind": "link",
            "module": "onesignal",
            "api": ONESIGNAL_CONFIG["api_base"],
        })

    # 10b. Social Publishing — Multi-Channel Post + Publications Manager + 4 Dedicated Channels + API/Token Config
    if SOCIAL_CONFIG.get("active"):
        sidebar.append({
            "key": "social",
            "label": "Đăng bài mạng xã hội",
            "kind": "group",
            "module": "social",
            "children": [
                {
                    "key": "social:multi",
                    "label": "Đăng bài chung (Đa kênh)",
                    "kind": "link",
                    "module": "social",
                    "type": "multi",
                    "api": SOCIAL_CONFIG["posts_endpoint"],
                },
                {
                    "key": "social:publications",
                    "label": "Quản lý bài đã đăng",
                    "kind": "link",
                    "module": "social",
                    "type": "publications",
                    "api": "/api/admin/social/publications",
                },
                {
                    "key": "social:zalo_oa",
                    "label": "Zalo OA",
                    "kind": "link",
                    "module": "social",
                    "type": "zalo_oa",
                    "api": f"{SOCIAL_CONFIG['posts_endpoint']}?platform=zalo_oa",
                },
                {
                    "key": "social:zalo_personal",
                    "label": "Zalo cá nhân",
                    "kind": "link",
                    "module": "social",
                    "type": "zalo_personal",
                    "api": f"{SOCIAL_CONFIG['posts_endpoint']}?platform=zalo_personal",
                },
                {
                    "key": "social:facebook_page",
                    "label": "Facebook Fanpage",
                    "kind": "link",
                    "module": "social",
                    "type": "facebook_page",
                    "api": f"{SOCIAL_CONFIG['posts_endpoint']}?platform=facebook_page",
                },
                {
                    "key": "social:tiktok",
                    "label": "TikTok",
                    "kind": "link",
                    "module": "social",
                    "type": "tiktok",
                    "api": f"{SOCIAL_CONFIG['posts_endpoint']}?platform=tiktok",
                },
                {
                    "key": "social:config",
                    "label": "Cấu hình API & Token",
                    "kind": "link",
                    "module": "social",
                    "type": "config",
                    "api": "/api/admin/social/provider-config",
                },
            ],
        })
        sidebar.append({
            "key": "social_monitor",
            "label": "Giám sát hoạt động MXH",
            "kind": "link",
            "module": "social_monitor",
            "api": "/api/admin/social/activity-monitor",
        })

    # 11. SEO Pages
    seopage_children = [
        {
            "key": f"seopage:{sp_type}",
            "label": sp_label,
            "kind": "link",
            "module": "seopage",
            "type": sp_type,
            "api": f"/api/content/singleton/seopage?type={sp_type}",
        }
        for sp_type, sp_label in SEOPAGE_CONFIG["pages"].items()
    ]
    if seopage_children:
        sidebar.append({
            "key": "seopage",
            "label": "Quản lý SEO page",
            "kind": "group",
            "module": "seopage",
            "children": seopage_children,
        })

    # 12. Settings & System Integrations (Site Setting, SMTP, AI)
    sidebar.append({
        "key": "system_settings",
        "label": "Thiết lập hệ thống",
        "kind": "group",
        "module": "system",
        "children": [
            {
                "key": "setting:site",
                "label": "Cài đặt cấu hình",
                "kind": "link",
                "module": "setting",
                "api": "/api/content/singleton/setting",
            },
            {
                "key": "setting:smtp",
                "label": "Cấu hình SMTP Email",
                "kind": "link",
                "module": "smtp",
                "api": "/api/admin/smtp-settings",
            },
            {
                "key": "setting:ai",
                "label": "Cấu hình AI",
                "kind": "link",
                "module": "ai",
                "api": "/api/admin/ai-settings",
            },
        ],
    })

    return sidebar


# Websites that share Sota news / case study. Order = display order in the admin form.
PUBLIC_SITES_CONFIG: list[dict[str, str]] = [
    {"code": "main", "label": "Website chính TITKUL"},
    {"code": "mamnon", "label": "Website Mầm non"},
    {"code": "phothong", "label": "Website Phổ thông (cấp 1-2-3)"},
]
PUBLIC_SITE_CODES: tuple[str, ...] = tuple(item["code"] for item in PUBLIC_SITES_CONFIG)


def build_admin_module_config(*, runtime_flags: dict[str, Any]) -> dict[str, Any]:
    safe_flags = {key: bool(val) for key, val in runtime_flags.items()}
    payload: dict[str, Any] = {
        "version": "1.0",
        "languages": LANGUAGES_CONFIG,
        "auth_model": AUTH_MODEL_CONFIG,
        "runtime_flags": safe_flags,
        "media": MEDIA_CONFIG,
        "public_sites": PUBLIC_SITES_CONFIG,
        "modules": {
            "groups": GROUPS_CONFIG,
            "product": PRODUCT_CONFIG,
            "news": NEWS_CONFIG,
            "static": STATIC_CONFIG,
            "seopage": SEOPAGE_CONFIG,
            "photo_static": PHOTO_STATIC_CONFIG,
            "photo_multi": PHOTO_MULTI_CONFIG,
            "inbox": INBOX_CONFIG,
            "setting": SETTING_CONFIG,
            "places": PLACES_CONFIG,
            "orders": ORDERS_CONFIG,
            "onesignal": ONESIGNAL_CONFIG,
            "social": SOCIAL_CONFIG,
            "users": USERS_CONFIG,
            "integrations": INTEGRATIONS_CONFIG,
        },
        "sidebar": _build_sidebar(safe_flags),
    }
    return copy.deepcopy(payload)
