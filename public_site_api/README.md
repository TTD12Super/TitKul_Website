# TITKUL Public Site API (`public_site_api`)

Dịch vụ **FastAPI** độc lập chuyên phục vụ dữ liệu công khai, hình ảnh/tài liệu HDSD, thống kê lượt truy cập và tiếp nhận biểu mẫu Liên hệ / Đăng ký cho cả **3 website công khai** của TITKUL (`main`, `mamnon`, `phothong`).

---

## 1. Nguyên tắc bảo mật & Phân tách quyền CSDL

- `public_site_api` chạy tách biệt hoàn toàn với `sota_api` và **không bao giờ mở hay gọi tới các API quản trị có xác thực của Sota**.
- Kết nối trực tiếp vào MySQL/MariaDB bằng tài khoản quyền tối thiểu (`titkul_public_api` được khởi tạo tự động qua `scripts/provision_public_db_account.py`):
  - Chỉ có quyền `SELECT` trên các bảng nội dung công khai và view cấu hình (`hotline`, `zalo`).
  - Chỉ có quyền `INSERT` trên bảng tiếp nhận liên hệ (`table_contact`) và đăng ký tư vấn/tập huấn (`table_newsletter`).
  - Quyền giới hạn cập nhật bộ đếm lượt truy cập (`table_counter`, `table_user_online`).
- Chỉ mở quyền đọc tĩnh cho các thư mục ảnh công khai được phép: `upload/news`, `upload/photo`, `upload/product`, `upload/seopage`. Chặn hoàn toàn đường dẫn ẩn, tệp sao lưu và path traversal.

---

## 2. Các nhóm Endpoint chính

| Endpoint | Mô tả |
| --- | --- |
| `GET /api/health` | Kiểm tra trạng thái hoạt động và cấu hình kết nối CSDL. |
| `GET /api/public/home?site=main\|mamnon\|phothong` | Dữ liệu trang chủ theo từng website (`lang=vi\|en`). |
| `GET /api/public/products`, `/api/public/products/by-slug/{slug}` | Danh sách và chi tiết sản phẩm, tính năng, lợi ích, hình ảnh & video. |
| `GET /api/public/articles?type=...&site=main\|mamnon\|phothong` | Danh sách bài viết (`tin-tuc`, `dich-vu`, `du-an`, `tinh-nang`, `huong-dan`, `case-study` của web chính) lọc theo đúng `site`. |
| `GET /api/public/articles/by-slug/{slug}?type=...&site=...` | Chi tiết bài viết kèm bộ sưu tập ảnh (`table_gallery`), video và bài liên quan. |
| `GET /api/public/mamnon/case-studies`, `.../by-slug/{slug}` | API riêng biệt chỉ đọc **Case Study Mầm non** (`type='case-study-mamnon'`). |
| `GET /api/public/phothong/case-studies`, `.../by-slug/{slug}` | API riêng biệt chỉ đọc **Case Study Phổ thông** (`type='case-study-phothong'`). |
| `GET /api/public/site-guides?site=main\|mamnon\|phothong` | Danh sách tài liệu & video **HDSD riêng của từng website** (`guide-main`, `guide-mamnon`, `guide-phothong`). |
| `GET /api/public/site-guides/{guide_id}/file` | Truyền phát an toàn tệp PDF HDSD đã tải lên Sota (`upload/file`). |
| `GET /api/public/videos`, `/api/public/pages/{type}`, `/api/public/search`, `/api/public/config` | Thư viện video, trang tĩnh pháp lý/giới thiệu, tìm kiếm sản phẩm và cấu hình Hotline/Zalo/reCAPTCHA. |
| `POST /api/public/contact`, `/api/public/registration`, `/api/public/training-registration` | Tiếp nhận biểu mẫu Liên hệ, Phiếu đăng ký dịch vụ & Đăng ký tập huấn (có chống spam honeypot, giới hạn tần suất theo IP thật và gửi email SMTP thông báo). |
| `POST /api/public/visit` | Ghi nhận thống kê lượt truy cập (tự bỏ qua bot/crawler/prefetch). |

---

## 3. Cài đặt & Khởi chạy

```bash
cd public_site_api
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Điền thông tin PUBLIC_DB_* và PUBLIC_ALLOWED_ORIGINS trong .env
uvicorn app:app --reload --host 127.0.0.1 --port 8102
```

### Biến môi trường quan trọng khi lên Production

- `PUBLIC_DB_HOST`, `PUBLIC_DB_PORT`, `PUBLIC_DB_NAME`, `PUBLIC_DB_USER`, `PUBLIC_DB_PASSWORD`, `PUBLIC_DB_PREFIX=table_`
- `PUBLIC_SITE_ROOT`: Đường dẫn tới thư mục gốc dự án (chứa `upload/` và `assets/`).
- `PUBLIC_ALLOWED_ORIGINS`: Danh sách đủ 3 domain HTTPS phân tách bằng dấu phẩy (ví dụ: `https://titkul.vn,https://mamnon.titkul.vn,https://phothong.titkul.vn`).
- `PUBLIC_SMTP_*`, `PUBLIC_ADMIN_EMAIL` (tùy chọn gửi thông báo email) và `PUBLIC_RECAPTCHA_*` (nếu bật xác thực reCAPTCHA).

---

## 4. Kiểm thử tự động

```bash
cd public_site_api
PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v
```
