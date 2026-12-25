# Sota FastAPI

FastAPI chạy cạnh Sota PHP để thử local và tiếp quản các thao tác nghiệp vụ qua API bridge. Giao diện quản trị PHP được giữ nguyên. Danh sách đối chiếu chức năng nằm trong [PARITY.md](PARITY.md).

## Chạy local

```bash
cd sota_api
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp env.example .env
# Điền DB, JWT_SECRET và origin của trang PHP vào .env
uvicorn app:app --reload --host 127.0.0.1 --port 8101
```

Không commit `.env`. Dùng secret ngẫu nhiên đủ dài cho `JWT_SECRET`; cấu hình chính xác `TRUSTED_ORIGINS`. Local HTTP dùng `COOKIE_SECURE=false`. Production cần HTTPS, `COOKIE_SECURE=true`, origin HTTPS cụ thể và secret riêng. `.env` local hiện có thông tin kết nối riêng của máy; không đưa nội dung file này vào log hoặc câu trả lời.

`local-router.php` chặn truy cập HTTP tới thư mục `sota_api/` và đường dẫn ẩn. Khi chạy PHP built-in server, phải dùng router này; khi chạy Apache, `.htaccess` trong `sota_api/` cũng chặn truy cập trực tiếp.

## Các nhóm API

| Nhóm | Mô tả |
| --- | --- |
| `/api/auth/*` | Đăng nhập, hồ sơ, đổi mật khẩu, logout và reset qua email nếu SMTP được cấu hình. |
| `/api/resources/*`, `/api/content/*`, `/api/catalog/*` | CRUD có allowlist, scope và route riêng cho nội dung/catalog. |
| `/api/galleries`, `/api/photos`, `/api/media/*` | Gallery, photo manager, upload, xóa tệp và watermark. Gallery hỗ trợ PDF, Office, ZIP/RAR và MP4/WEBM/MOV. |
| `/api/elfinder` | Connector elFinder 2.x: file local, thùng rác/khôi phục, upload, copy/move, archive ZIP/TAR/GZIP/BZIP2/XZ và FTP/FTPS netmount. |
| `/api/orders/*`, `/api/admin/places` | Tra cứu/lọc, chi tiết, cập nhật/xóa đơn hàng và danh sách địa điểm theo cấp cha. |
| `/api/admin/accounts/*`, `/api/admin/permission-groups/*` | Quản trị tài khoản admin/member và nhóm quyền. |
| `/api/admin/ai-settings`, `/api/ai/models`, `/api/ai/generate` | Chọn OpenAI, Google, Anthropic hoặc OpenAI-compatible, nhập key/model và gọi các luồng sinh nội dung Sota. |
| `/api/admin/onesignal-settings`, `/api/admin/onesignal/{id}/send` | Cấu hình OneSignal và gửi thông báo từ bản ghi đã lưu. |
| `/api/admin/social/*`, `/api/social/*` | Soạn bài mạng xã hội đa kênh, AI gợi ý chữ/sinh ảnh thật, gói chia sẻ QR Zalo cá nhân, kết nối OAuth (Zalo OA, Facebook Page, TikTok) và hàng đợi xuất bản. |
| `/api/exports/*`, `/api/import/*` | API Excel dùng cho quản lý sản phẩm và bảng được cho phép. Import/export sản phẩm vẫn tắt ở cấu hình local hiện tại cho tới khi DB được đổi sang DB thử riêng. |

Giao diện PHP gọi FastAPI để lưu cấu hình website, biên dịch ngôn ngữ, Excel sản phẩm và các thao tác AI. Biên dịch ngôn ngữ đang bật ở cấu hình local và chỉ ghi các tệp PHP ngôn ngữ trong checkout; form thêm/sửa/xóa dòng dịch vẫn dùng luồng PHP cũ. Lưu cấu hình website và Excel import/export thật vẫn bị khóa cho tới khi cấu hình DB thử riêng. Form import nhận `.xls` và `.xlsx`, có chế độ kiểm tra mặc định chỉ đọc DB và không ghi dữ liệu.

Các endpoint quản trị yêu cầu session/token admin hợp lệ. Xem chính xác trạng thái và điều kiện của từng chức năng tại [PARITY.md](PARITY.md).

## Cấu hình AI và OneSignal

Nhập khóa trong trang quản trị. API mã hóa credential AES-GCM dưới `sota_api/.runtime`, dùng `AI_SETTINGS_SECRET` hoặc `JWT_SECRET` làm khóa mã hóa. File runtime được tạo với quyền chỉ chủ sở hữu đọc/ghi. API chỉ trả trạng thái đã cấu hình và vài ký tự cuối đã che; không ghi key ra log.

AI hỗ trợ OpenAI, Google, Anthropic và endpoint tương thích OpenAI. Với endpoint tùy chọn, API yêu cầu HTTPS, chặn địa chỉ IP riêng/loopback/link-local và không theo redirect. OneSignal cần App ID và REST API key hợp lệ để gửi thật.

## Quy tắc an toàn chính

- Cookie yêu cầu same-origin/CSRF; CORS chỉ cho origin trong `TRUSTED_ORIGINS`.
- Request bị giới hạn kích thước; upload bị giới hạn 25 MB và kiểm tra phần mở rộng lẫn nội dung.
- API không trả mật khẩu/hash/session/token qua CRUD chung. Mật khẩu FastAPI dùng PBKDF2-SHA256.
- elFinder chặn symlink, path traversal, mục ẩn và executable web trong upload. FTP mặc định cần FTPS hoặc allowlist host trong `SOTA_FTP_ALLOWED_HOSTS`; tùy chọn FTP thường phải bật rõ bằng `SOTA_FTP_ALLOW_INSECURE=true`.
- FTP mount gắn với admin hiện tại, hết hạn sau 2 giờ và bị giới hạn 2.000 mục/100 MB cho copy và traversal. Archive có giới hạn số file và tổng dung lượng bung.
- Không thể xóa/tắt tài khoản quản trị đang đăng nhập hoặc quản trị viên đang hoạt động cuối cùng.

## Mật khẩu admin PHP hiện tại

PHP cũ dùng `md5(secret + password + salt)`, nhưng checkout này từng sinh `secret` và `salt` ngẫu nhiên khi nạp cấu hình nên không thể kiểm tra hash cũ ổn định. Database trong `.env` đã có `password_hash_v2`; một tài khoản admin FastAPI riêng đã được tạo và luồng đăng nhập/đổi mật khẩu API đã kiểm tra. Tài khoản admin PHP cũ không bị đổi. SMTP chưa cấu hình nên yêu cầu đặt lại mật khẩu chỉ trả phản hồi chung, chưa gửi được email.

## Vận hành Đăng bài Mạng xã hội (Social Publishing)

### 1. Sao lưu và chạy Migration

Trước khi chạy migration trên MySQL, luôn sao lưu dữ liệu và đối chiếu `DB_PREFIX` trong `.env` (mặc định là `table_`; nếu khác `table_` cần đổi tiền tố bảng trong file SQL tương ứng):

```bash
mysqldump --single-transaction --routines --triggers -u <DB_USER> -p <DB_NAME> > backup_before_002_social.sql
mysql -u <DB_USER> -p <DB_NAME> < sota_api/migrations/002_social_publishing.sql
```

### 2. Khóa mã hóa Token AEAD và xoay khóa (Key Rotation)

- Khai báo `SOCIAL_TOKEN_ENCRYPTION_KEY` riêng biệt (tối thiểu 32 byte ngẫu nhiên, không dùng chung với `JWT_SECRET`).
- Khi cần xoay khóa không gián đoạn, đặt theo định dạng keyring với khóa mới đứng đầu:
  `SOCIAL_TOKEN_ENCRYPTION_KEY=v2:<khóa_mới_tối_thiểu_32_byte>,v1:<khóa_cũ_tối_thiểu_32_byte>`
- Gọi `POST /api/admin/social/accounts/{account_id}/refresh-capabilities` cho từng tài khoản đã kết nối để giải mã bằng `v1` và mã hóa lại sang `v2`. Sau khi toàn bộ hàng trong `table_social_accounts` có `token_key_version=2`, có thể bỏ `v1` khỏi `.env`.

### 3. Chạy Worker hàng đợi MySQL

Việc đăng bài, kiểm tra trạng thái (`poll_status`) và xóa bài trên nền tảng chạy qua tiến trình worker độc lập dùng cơ chế claim lease nguyên tử trên `table_social_jobs`:

```bash
cd sota_api
# Chạy một lượt các job đến hạn rồi thoát (phù hợp kiểm thử/cron):
.venv/bin/python -m social_worker --once

# Chạy liên tục dưới systemd / supervisor:
.venv/bin/python -m social_worker --interval 5 --lease-seconds 90 --batch-size 10
```

### 4. Callback OAuth, Domain Media và giới hạn từng nền tảng

- **Callback URL cố định** đăng ký trên Developer Portal:
  - Zalo OA: `<API_PUBLIC_BASE_URL>/api/social/oauth/zalo_oa/callback`
  - Facebook Page: `<API_PUBLIC_BASE_URL>/api/social/oauth/facebook_page/callback`
  - TikTok: `<API_PUBLIC_BASE_URL>/api/social/oauth/tiktok/callback`
- Khai báo danh sách URL frontend nhận redirect sau OAuth trong `SOCIAL_OAUTH_REDIRECT_ALLOWLIST` và domain HTTPS phục vụ tệp media trong `SOCIAL_MEDIA_PUBLIC_BASE_URL`.
- **Giới hạn quyền thực tế**:
  - **Zalo cá nhân**: Tuyệt đối không nhận số điện thoại/mật khẩu và không tự động đăng. Hệ thống tạo gói chia sẻ có thời hạn kèm mã QR (`POST /api/admin/social/targets/{id}/share-package`) mở trang Mobile Web Share để nhân sự copy chữ + đẩy ảnh gốc sang ứng dụng Zalo và xác nhận thủ công. Có thể thu hồi mã QR tức thì qua `DELETE /api/admin/social/share-packages/{package_id}`.
  - **Zalo OA**: Yêu cầu tiêu đề (`<= 150` ký tự), mô tả tóm tắt (`<= 300` ký tự) và ảnh bìa HTTPS.
  - **Facebook Page**: Yêu cầu Page task `CREATE_CONTENT` và quyền `pages_manage_posts`. Xóa bài qua API chỉ bật khi `META_APP_DELETE_API_APPROVED=true`; mặc định trả `409 manual_required` kèm liên kết để xóa trong Meta Business Suite, không đánh dấu xóa giả trong DB.
  - **TikTok**: Tách độc lập `video.publish`, `video.upload`, `video.list`, `video.manage`. Khi `TIKTOK_APP_AUDIT_APPROVED=false`, hệ thống chặn đăng trực tiếp `PUBLIC_TO_EVERYONE`. Đăng ảnh/video `PULL_FROM_URL` bắt buộc URL thuộc prefix HTTPS đã xác minh trong `TIKTOK_VERIFIED_MEDIA_PREFIXES` (ảnh `.png` nội bộ sẽ được worker tự động chuyển sang `.jpg` trong `upload/social/`).
  - **AI Gợi ý & Tạo ảnh**: `generate-copy` chỉ trả JSON gợi ý, không tự ghi đè bài hay tự đăng; `generate-image` gọi API sinh ảnh thật (Google Imagen/Gemini Image hoặc OpenAI Images, có thể ghi đè qua `SOCIAL_IMAGE_PROVIDER` / `SOCIAL_IMAGE_MODEL` / `SOCIAL_IMAGE_API_KEY`) và lưu tệp đã kiểm tra chữ ký vào `upload/social/`.

### 5. Khôi phục Job bị kẹt và xử lý lỗi hàng đợi

- Nếu worker dừng đột ngột khi đang xử lý (`state='running'`), sau khi `lease_until` hết hạn worker kế tiếp sẽ tự nhận lại job. Trước khi gọi nền tảng, worker kiểm tra `external_post_id` và `provider_publish_id` trên target để đối chiếu/poll trạng thái thay vì gửi đăng lặp lại.
- Job chưa chạy (`state='queued'`) có thể hủy qua `POST /api/admin/social/jobs/{job_id}/cancel`.
- Lỗi tạm thời (timeout, HTTP 429, 5xx) tự thử lại theo exponential backoff tới `max_attempts` rồi chuyển sang `dead_letter`; lỗi quyền hoặc dữ liệu dừng ngay ở `failed`. Sau khi khắc phục quyền/cấu hình, dùng `POST /api/admin/social/targets/{target_id}/retry` để xếp hàng lại.


