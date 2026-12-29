# TITKUL Sota Admin

Tài liệu này mô tả trạng thái hiện tại của Sota Admin trong workspace. Source giao diện, bản build tĩnh và backend API nằm ở ba thư mục riêng.

## Kiến trúc

```mermaid
flowchart LR
  Browser[Trình duyệt] -->|/sota/#/...| React[React Admin]
  React -->|/api/*| FastAPI[FastAPI :8101]
  FastAPI -->|PyMySQL| DB[(MySQL hoặc MariaDB)]
```

| Đường dẫn | Vai trò |
| --- | --- |
| [`../sota_admin`](../sota_admin) | Source giao diện React 19, TypeScript, Vite và React Router. |
| [`../sota`](../sota) | Bản build tĩnh đang được phục vụ. Chứa `index.html`, JavaScript, CSS, logo và `.htaccess`. |
| `sota_api/` | Backend FastAPI, tích hợp MySQL/MariaDB bằng PyMySQL. |

Giao diện dùng `HashRouter`, vì vậy các trang có dạng `/sota/#/orders`. Vite dev server chuyển tiếp `/api` tới FastAPI. FastAPI cũng có route phục vụ bản build tại `/sota/`. Source hiện tại không có tệp PHP trong ba thư mục Sota nêu trên. Backend truy cập schema Sota trong MySQL/MariaDB trực tiếp.

Khi phục vụ bằng Apache, `sota/.htaccess` tắt liệt kê thư mục và chặn chạy tệp PHP. `sota_api/.htaccess` chặn truy cập trực tiếp vào thư mục API.

## Các khu vực trong giao diện

- Dashboard và thống kê.
- Sản phẩm, tin tức, danh mục, trang tĩnh và SEO.
- Ảnh tĩnh, thư viện ảnh, quản lý media và watermark.
- Social Studio, bài đăng đa kênh và cấu hình tài khoản.
- Inbox, liên hệ, newsletter, đơn hàng và địa điểm.
- OneSignal, tài khoản quản trị, hồ sơ và cài đặt.

Các route UI được khai báo trong [`../sota_admin/src/App.tsx`](../sota_admin/src/App.tsx). Sidebar và module đang hiển thị được lấy từ API cấu hình, nên route có trong source chưa đồng nghĩa mọi module đều bật trong môi trường đang chạy.

## Các nhóm API

Các endpoint chính được khai báo trong `sota_api/app.py` và router social/elFinder.

| Nhóm | Chức năng |
| --- | --- |
| `/api/health`, `/api/health/db` | Kiểm tra API và kết nối CSDL. Endpoint DB chỉ chạy truy vấn `SELECT 1`. |
| `/api/auth/*` | Đăng nhập, xác thực người dùng, hồ sơ, đổi mật khẩu, đăng xuất và luồng đặt lại mật khẩu. |
| `/api/resources/*`, `/api/content/*`, `/api/catalog/*` | Truy vấn và quản lý tài nguyên, nội dung, catalog và trang đơn. Các resource được giới hạn theo allowlist trong backend. |
| `/api/orders/*`, `/api/inbox/*` | Đơn hàng, liên hệ, newsletter và thao tác email. Gửi email cần SMTP được cấu hình. |
| `/api/galleries/*`, `/api/photos/*`, `/api/media/*`, `/api/elfinder/*` | Gallery, ảnh, upload, thumbnail, watermark và file manager. elFinder chịu feature flag riêng. |
| `/api/admin/*` | Dashboard, module config, notification, tài khoản, địa điểm, AI, SMTP, OneSignal, sitemap, cache và social admin. |
| `/api/ai/*`, `/api/exports/*`, `/api/import/*`, `/api/languages/*` | AI, Excel, import/export và biên dịch ngôn ngữ. Một số thao tác bị chặn nếu feature flag tương ứng tắt. |
| `/api/social/*` | OAuth callback, webhook và các endpoint hỗ trợ đăng bài. Mạng xã hội dùng worker riêng để xử lý hàng đợi. |

Các endpoint quản trị được bảo vệ yêu cầu Bearer token hợp lệ. Callback OAuth và webhook dùng cơ chế xác thực riêng. Giao diện hiện lưu token ở `localStorage` khi chọn ghi nhớ đăng nhập, hoặc `sessionStorage` cho phiên hiện tại.

## Chạy local

### 1. Cấu hình và chạy API

```bash
cd sota_api
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp env.example .env
```

Điền cấu hình CSDL và secret trong file `.env` của thư mục `sota_api`, sau đó chạy API.

```bash
python -m uvicorn app:app --reload --host 127.0.0.1 --port 8101
```

### 2. Chạy giao diện React

Mở terminal khác ở thư mục gốc của project.

```bash
cd sota_admin
npm ci
npm run dev
```

Mặc định Vite chạy ở `http://127.0.0.1:5173` và proxy `/api` tới `http://127.0.0.1:8101`. Có thể đổi đích proxy bằng `SOTA_API_PROXY_TARGET`.

Kiểm tra nhanh API bằng các request chỉ đọc.

```bash
curl http://127.0.0.1:8101/api/health
curl http://127.0.0.1:8101/api/health/db
```

Trong development, tài liệu OpenAPI có tại `/docs`, `/redoc` và `/openapi.json`. Backend tắt các route tài liệu này khi `APP_ENV=production`.

## Build và phục vụ

Lệnh `npm run build` chạy TypeScript rồi build Vite vào `../sota`. Cấu hình đặt `emptyOutDir: true`, nên build sẽ xóa nội dung cũ trong `sota/` trước khi tạo bản mới. Hãy sao lưu hoặc xác nhận thư mục đích trước khi chạy. Không dùng lệnh này nếu muốn giữ nguyên bundle hiện tại.

Build có thể được phục vụ như static files dưới `/sota/`. Nếu triển khai API ở dịch vụ riêng, cấu hình reverse proxy để `/api` đi tới FastAPI. Giữ giao diện và API cùng origin nếu có thể, đồng thời cấu hình đúng `TRUSTED_ORIGINS`.

`npm run preview` phục vụ bản tĩnh ở port 4173. Proxy khai báo trong `server.proxy` chỉ áp dụng cho Vite dev server. Khi dùng preview, cần có reverse proxy hoặc cấu hình API endpoint phù hợp.

## Cấu hình, dữ liệu và migration

`sota_api/env.example` là file mẫu. Tên file hiện tại là `env.example`, không phải `.env.example`. Không commit `.env` hoặc dữ liệu trong thư mục `sota_api/.runtime/`. Các secret provider và khóa mã hóa phải được giữ riêng theo môi trường.

Database dùng MySQL/MariaDB. `DB_PREFIX` mặc định trong file mẫu là `table_`. Hãy kiểm tra schema và prefix thực tế trước khi dùng migration.

| Cờ trong `env.example` | Giá trị mẫu | Phạm vi |
| --- | --- | --- |
| `SOTA_PRODUCT_IMPORT_ENABLED` | `false` | Import sản phẩm. |
| `SOTA_PRODUCT_EXPORT_ENABLED` | `false` | Export sản phẩm. |
| `SOTA_LANGUAGE_TOOLS_ENABLED` | `false` | Công cụ ngôn ngữ và resource `lang`. |
| `SOTA_LANGUAGE_COMPILE_ENABLED` | `false` | Compile file ngôn ngữ. |
| `SOTA_SITE_SETTINGS_WRITE_ENABLED` | `false` | Ghi cấu hình website. |
| `SOTA_ELFINDER_ENABLED` | `true` | Bật connector elFinder. |

Đây là giá trị mẫu. Cấu hình thực tế được đọc từ môi trường chạy API và có thể khác. API module config trả trạng thái feature cho giao diện.

Thư mục `migrations/` có hai migration hiện tại.

- `001_add_password_hash_v2.sql` thêm cột hash mật khẩu mới vào bảng user.
- `002_social_publishing.sql` tạo schema cho tài khoản, bài đăng, target, job, OAuth state, share package và audit log mạng xã hội.

Sao lưu CSDL trước khi chạy migration. Nếu `DB_PREFIX` khác `table_`, rà lại tên bảng trong SQL trước khi áp dụng. Migration không được chạy tự động khi khởi động API.

Production cần `APP_ENV=production`, `JWT_SECRET` ngẫu nhiên tối thiểu 32 byte, `COOKIE_SECURE=true`, thông tin CSDL đầy đủ, `TRUSTED_ORIGINS` là origin HTTPS cụ thể và `PUBLIC_BASE_URL` HTTPS hợp lệ. AI, SMTP, OneSignal và OAuth cần credential riêng nếu sử dụng. Việc tích hợp provider cần được xác minh bằng credential và môi trường tương ứng.

Social publishing dùng tiến trình worker riêng. Chạy từ thư mục `sota_api`.

```bash
.venv/bin/python -m social_worker --once
.venv/bin/python -m social_worker --interval 5 --lease-seconds 90 --batch-size 10
```

Lệnh đầu xử lý một lượt job đến hạn. Lệnh thứ hai chạy worker liên tục và phù hợp để quản lý bằng supervisor trong môi trường triển khai.

### Lưu media social trên Cloudflare R2

Sota có thể mirror tệp trong thư mục `upload/social/` sang R2. Bản local vẫn được giữ để Sota Admin xem và quản lý. Worker kiểm tra object trên R2 trước khi tạo URL gửi cho nền tảng, gồm cả media cũ được lưu local trước khi bật R2.

1. Cài dependency bằng `pip install -r requirements.txt` rồi khởi động lại API và worker.
2. Trong Sota Admin, mở **Mạng xã hội → Cấu hình**. Nhập R2 S3 API Endpoint, bucket, Access Key ID và Secret Access Key.
3. Bật public access cho bucket bằng `r2.dev` để thử hoặc gắn custom domain. Nhập URL public của bucket vào `SOCIAL_MEDIA_PUBLIC_BASE_URL` trong cùng trang cấu hình. Đây là domain dùng để đọc object, khác S3 API Endpoint dùng để ghi object.
4. Dùng token Object Read & Write giới hạn cho bucket social. Không đưa key vào Git, issue hay chat. Nếu key bị lộ, thu hồi và tạo key mới.
5. Tải ảnh qua trình soạn bài social. Sota trả trạng thái lưu local/R2. Khi đăng, URL được tạo theo object key `upload/social/<filename>`.

Endpoint S3 cần có dạng `https://<account-id>.r2.cloudflarestorage.com`, còn tên bucket nhập riêng. Tham khảo hướng dẫn [Boto3 với R2](https://developers.cloudflare.com/r2/examples/aws/boto3/) và [public buckets](https://developers.cloudflare.com/r2/buckets/public-buckets/).

Kiểm thử offline cho adapter R2 chạy bằng lệnh sau. Các test dùng fake client nên không gọi Cloudflare hay Zalo.

```bash
PYTHONPATH=. .venv/bin/python -m unittest discover -s tests -v
```

## Kiểm tra và giới hạn đã biết

- `sota_api/PARITY.md` là tài liệu từ giai đoạn chuyển tiếp PHP. Nội dung trong đó còn mô tả giao diện PHP cũ và không phản ánh kiến trúc React hiện tại.
- TypeScript check và Vite production build thành công. Vite cảnh báo bundle JavaScript lớn hơn ngưỡng 500 kB.
- Route introspection tìm thấy 107 API route registrations. 19 file Python trong source API đã parse thành công. API health, DB health, trang `/sota/`, JavaScript và CSS đang trả HTTP 200 ở môi trường local được kiểm tra.
- Vite cảnh báo bundle JavaScript lớn hơn ngưỡng 500 kB. Build vẫn thành công.
- R2 test suite xác nhận cấu hình partial, mã hóa secret, URL object và logic PUT/HEAD bằng fake client. Tích hợp R2/Zalo trực tiếp chưa được xác minh trong lượt này vì môi trường hiện tại chưa cài boto3 và không kết nối được PyPI.
