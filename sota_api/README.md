# TITKUL Sota Admin Backend (`sota_api`)

Backend FastAPI phục vụ hệ thống quản trị **Sota Admin** (`/sota/`), quản lý nội dung đa website (Web chính, Mầm non, Phổ thông), kho media/watermark, trợ lý AI và hệ thống xuất bản – giám sát mạng xã hội đa nền tảng (**Social Studio**).

---

## 1. Kiến trúc & Thành phần

```mermaid
flowchart LR
  AdminUI["Sota Admin SPA\n(/sota/#/*)"] -->|/api/*| SotaAPI["sota_api (:8101)"]
  SotaAPI -->|PyMySQL Pool| DB[(MySQL / MariaDB)]
  Worker["social_worker"] -->|Lease Lock| DB
  SotaAPI & Worker <--> Upload["../upload/*"]
  Worker -->|REST / OAuth2| Platforms["Facebook Fanpage\nZalo OA · Zalo QR · TikTok"]
```

| Tệp / Thư mục | Vai trò |
| --- | --- |
| `app.py` | Ứng dụng FastAPI chính: xác thực JWT/phiên, CRUD nội dung, bộ sưu tập ảnh (`table_gallery`), sản phẩm, HDSD, SEO, Inbox, đơn hàng, phục vụ SPA `/sota/`. |
| `module_config.py` | Cấu hình toàn bộ schema menu & form cho Sota Admin (Sản phẩm, Tin tức đa site, 3 mục Case Study riêng, 3 mục HDSD riêng, Trang tĩnh, Banner/Photo). |
| `rich_html.py` | Chuẩn hóa nội dung trình soạn thảo Rich HTML / CKEditor (tự bọc `<p>`, giải mã entity cũ an toàn, lọc XSS). |
| `social_publishing.py` & `social_providers/` | Đăng bài chữ, album ảnh, video, hẹn giờ và **đồng bộ ngược (Reverse Sync)** cho Facebook Fanpage, Zalo OA, Zalo cá nhân (QR) và TikTok. |
| `social_worker.py` | Tiến trình chạy nền xử lý hàng đợi `social_jobs` với cơ chế khóa thuê bao (lease lock) chống xử lý trùng và khóa refresh token theo từng tài khoản. |
| `social_activity_monitor.py` | Thu thập & tổng hợp biểu đồ tương tác, lượt xem, cảm xúc theo khoảng ngày `Từ ngày → Đến ngày` trên Zalo OA, Facebook Fanpage và TikTok. |
| `social_link_preview.py` | Trích xuất thẻ OpenGraph (ảnh đại diện, tiêu đề, tên miền) để hiển thị bản xem trước liên kết chuẩn xác cho Facebook & Zalo OA. |
| `tiktok_media_reshape.py` & `social_video_probe.py` | Kiểm tra codec/khung hình bằng `ffprobe` và tự động chuẩn hóa kích thước ảnh/video hợp lệ trước khi đăng TikTok. |
| `thumb_service.py` & `elfinder_api.py` | Tạo ảnh thu nhỏ có đóng dấu watermark (chống xử lý trùng đồng thời) và trình quản lý tệp elFinder. |
| `scripts/` | Script tiện ích (`import_hardcoded_guides.py` đồng bộ HDSD về Sota, `seed_mamnon_case_studies.py` khởi tạo Case Study Mầm non mặc định). |

---

## 2. Cài đặt & Chạy Local

```bash
cd sota_api
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp env.example .env
```

Cập nhật thông tin kết nối MariaDB (`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_PREFIX=table_`) và các khóa bảo mật (`JWT_SECRET` tối thiểu 32 ký tự, `SOCIAL_TOKEN_ENCRYPTION_KEY`, `SOTA_LEGACY_SECRET`, `SOTA_LEGACY_SALT`) trong `.env`.

### Khởi chạy API & Worker

```bash
# Chạy API quản trị (phục vụ luôn giao diện tại http://127.0.0.1:8101/sota/)
.venv/bin/uvicorn app:app --reload --host 127.0.0.1 --port 8101

# Chạy worker xử lý hàng đợi đăng bài & hẹn giờ MXH (terminal riêng)
.venv/bin/python -m social_worker --interval 4 --lease-seconds 90 --batch-size 10
```

Kiểm tra trạng thái dịch vụ:

```bash
curl http://127.0.0.1:8101/api/health
curl http://127.0.0.1:8101/api/health/db
```

*(Khi `APP_ENV=production`, các đường dẫn `/docs`, `/redoc` và `/openapi.json` sẽ tự động tắt).*

---

## 3. Migrations cơ sở dữ liệu

Các tệp SQL nằm trong `migrations/` (kiểm tra `DB_PREFIX` trước khi chạy trên môi trường mới, luôn sao lưu DB trước khi áp dụng):

1. `001_add_password_hash_v2.sql` — Bổ sung cột mật khẩu chuẩn `PBKDF2-SHA256` (`password_hash_v2`), tự động nâng cấp liền mạch từ mật khẩu cũ khi đăng nhập.
2. `002_social_publishing.sql` — Khởi tạo bảng tài khoản MXH, bài viết, kênh đích, hàng đợi `social_jobs`, gói chia sẻ QR và nhật ký thao tác.
3. `003_social_reverse_sync_f3.sql` — Bổ sung trường trạng thái đồng bộ ngược nội dung từ nền tảng MXH về Sota.
4. `004_social_activity_monitor.sql` — Bảng lưu lịch sử chỉ số tương tác & cảm xúc theo ngày của tài khoản và bài đăng MXH.
5. `005_news_multi_site.sql` — Bổ sung cột `sites` (`main`, `mamnon`, `phothong`) cho phép xuất bản nội dung đa website.

---

## 4. Các nhóm Endpoint đặc trưng cho Đa Website & MXH

- **Tin tức đa website:** `GET/POST /api/content/news?type=tin-tuc` (nhận trường `sites`, ví dụ `"main,mamnon,phothong"`).
- **Case Study tách riêng từng website:**
  - Web chính: `/api/content/news?type=case-study` (cố định `sites="main"`).
  - Mầm non: `/api/content/case-study-mamnon` (cố định `sites="mamnon"`).
  - Phổ thông: `/api/content/case-study-phothong` (cố định `sites="phothong"`).
- **HDSD tách riêng từng website:** `/api/content/news?type=guide-main`, `guide-mamnon`, `guide-phothong` (hỗ trợ upload file PDF vào `upload/file` hoặc gắn URL tài liệu/video ngoài).
- **Bộ sưu tập / Album đính kèm:** `POST /api/galleries/upload`, `GET/POST /api/galleries`, `PATCH/DELETE /api/galleries/{id}` (hỗ trợ ảnh nháp `draft_hash` khi tạo bài mới và `parent_id` khi sửa bài).
- **Social Studio & Giám sát MXH:** `/api/admin/social/*`, `/api/social/*`, `/s/{token}` (trang chia sẻ QR Zalo cá nhân).

---

## 5. Chạy bộ kiểm thử tự động

Các bài kiểm thử tích hợp sử dụng bảng tạm (shadow tables `CREATE TABLE ... LIKE`) và thư mục upload tạm nên không làm ảnh hưởng dữ liệu thật:

```bash
cd sota_api
PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v
```
