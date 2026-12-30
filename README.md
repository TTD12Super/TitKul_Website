# Hệ sinh thái Website & Quản trị Sota — Công ty Cổ phần TITKUL

Kho mã nguồn hợp nhất (Monorepo) vận hành **3 website công khai** và **hệ thống quản trị nội dung & mạng xã hội Sota** của Công ty Cổ phần TITKUL, xây dựng hoàn toàn trên nền tảng **Next.js 16 (React 19, TypeScript)** và **FastAPI (Python)** kết nối cơ sở dữ liệu **MySQL / MariaDB** (không còn phụ thuộc mã nguồn PHP cũ).

---

## 1. Kiến trúc tổng thể

```mermaid
flowchart TD
  subgraph PublicSites["3 Website Công khai (Next.js 16)"]
    Main["public_site_react (:3001)\nWebsite TITKUL chính"]
    Mamnon["public_site_mamnon (:3002)\nTITKUL Mầm non"]
    Phothong["public_site_phothong (:3003)\nTITKUL Phổ thông (Cấp 1–2–3)"]
  end

  subgraph AdminUI["Quản trị Sota (React 19 SPA)"]
    SotaSPA["sota_admin -> build ra /sota/\nPhục vụ tại :8101/sota/"]
  end

  subgraph Backends["Backend Python (FastAPI + Worker)"]
    PublicAPI["public_site_api (:8102)\nAPI đọc nội dung & nhận Form"]
    SotaAPI["sota_api (:8101)\nAPI Quản trị CMS, AI & MXH"]
    Worker["social_worker\nHàng đợi đăng bài & hẹn giờ MXH"]
  end

  DB[(MySQL / MariaDB)]
  Uploads[("Thư mục upload/\nẢnh, PDF HDSD, Media MXH")]

  Main & Mamnon & Phothong -->|/api/public/* & /upload/*| PublicAPI
  SotaSPA -->|/api/*| SotaAPI
  PublicAPI -->|Tài khoản đọc/ghi giới hạn| DB
  SotaAPI -->|Tài khoản quản trị CMS| DB
  Worker --> DB
  SotaAPI & Worker <--> Uploads
  PublicAPI -->|Chỉ đọc media công khai| Uploads
```

---

## 2. Cấu trúc thư mục dự án

| Thư mục | Cổng mặc định | Vai trò |
| --- | --- | --- |
| [`public_site_react/`](./public_site_react) | `3001` | Website TITKUL chính (`/` Landing Page, `/trang-chu`, Sản phẩm, Case Study, Tin tức, Video, HDSD, Liên hệ). |
| [`public_site_mamnon/`](./public_site_mamnon) | `3002` | Website **TITKUL Mầm non** — giao diện hoạt hình tương tác 3 tầng (*Bầu trời → Mặt đất → Lòng đất*), nội dung chuyên biệt bậc Mầm non. |
| [`public_site_phothong/`](./public_site_phothong) | `3003` | Website **TITKUL Phổ thông** — chuyên trang dành cho khối Tiểu học, THCS & THPT. |
| [`public_site_api/`](./public_site_api) | `8102` | FastAPI phục vụ dữ liệu công khai cho cả 3 website, tách nội dung theo `site` (`main`, `mamnon`, `phothong`). |
| [`sota_admin/`](./sota_admin) | `5173` *(dev)* | Mã nguồn giao diện quản trị Sota Admin (React 19 + TypeScript + Vite). Khi chạy `npm run build` sẽ xuất ra [`sota/`](./sota). |
| [`sota/`](./sota) | `8101/sota/` | Bản build tĩnh của giao diện Sota Admin được `sota_api` phục vụ trực tiếp tại `/sota/`. |
| [`sota_api/`](./sota_api) | `8101` | FastAPI quản trị CMS (Sản phẩm, Tin tức đa site, Case Study riêng, HDSD riêng, SEO, Media, Inbox) + **Social Studio** (Facebook Fanpage, Zalo OA, Zalo cá nhân QR, TikTok, Giám sát tương tác MXH) + `social_worker`. |
| `upload/` | — | Kho tệp tải lên dùng chung (`upload/news`, `upload/product`, `upload/photo`, `upload/file`, `upload/social`, ...). *(Được `.gitignore` không đẩy lên Git).* |
| `assets/`, `deliverables/` | — | Tài nguyên ảnh tĩnh, font và bộ CSS thiết kế gốc dùng chung. |
| [`docs/`](./docs) | — | Tài liệu thiết kế và kế hoạch kiểm thử hệ thống. |

---

## 3. Cơ chế phân tách dữ liệu giữa 3 Website trên Sota

- **Tin tức (`tin-tuc`):** Cho phép chọn đăng đồng thời lên **1, 2 hoặc cả 3 website** (`Web chính`, `Mầm non`, `Phổ thông`) thông qua trường `sites`.
- **Case Study (Tách API & menu quản trị riêng biệt hoàn toàn):**
  - *Case Study* (`/api/content/news?type=case-study`) → chỉ hiển thị trên **Website chính**.
  - *Case Study Mầm non* (`/api/content/case-study-mamnon` → `/api/public/mamnon/case-studies`) → chỉ hiển thị trên **TITKUL Mầm non**.
  - *Case Study Phổ thông* (`/api/content/case-study-phothong` → `/api/public/phothong/case-studies`) → chỉ hiển thị trên **TITKUL Phổ thông**.
- **Hướng dẫn sử dụng — HDSD (Tách 3 mục riêng trên Sota):**
  - *HDSD Web chính* (`guide-main`), *HDSD Mầm non* (`guide-mamnon`), *HDSD Phổ thông* (`guide-phothong`) → xuất qua `/api/public/site-guides?site=main|mamnon|phothong` (hỗ trợ cả tải file PDF trực tiếp lên Sota lẫn gắn link tài liệu/video ngoài).
- **Sản phẩm, Video, Trang tĩnh, Cấu hình Hotline/Zalo:** Dùng chung nguồn dữ liệu chuẩn từ Sota (riêng Website Mầm non tự động lọc chỉ hiển thị nhóm giải pháp Mầm non).

---

## 4. Hướng dẫn khởi chạy nhanh ở môi trường Local

Yêu cầu cài sẵn: **Python >= 3.11**, **Node.js >= 20**, **MySQL / MariaDB** và **`ffmpeg`** (nếu sử dụng tính năng kiểm tra/chuẩn hóa video đăng MXH).

### Bước 1: Chạy 2 Backend FastAPI & Social Worker

```bash
# 1. Sota Admin API (:8101)
cd sota_api
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp env.example .env   # Điền thông tin DB, JWT_SECRET và khóa cấu hình
uvicorn app:app --reload --host 127.0.0.1 --port 8101

# 2. Social Worker (mở terminal riêng tại thư mục sota_api)
.venv/bin/python -m social_worker --interval 4 --lease-seconds 90 --batch-size 10

# 3. Public Site API (:8102, mở terminal riêng)
cd ../public_site_api
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # Điền thông tin PUBLIC_DB_*
uvicorn app:app --reload --host 127.0.0.1 --port 8102
```

### Bước 2: Build giao diện Sota Admin (khi sửa `sota_admin/`)

```bash
cd sota_admin
npm install
npm run build
# Truy cập trang quản trị tại: http://127.0.0.1:8101/sota/
```

### Bước 3: Chạy 3 Website Công khai

```bash
# Website chính (:3001)
cd public_site_react && npm install && npm run build && npm run start

# Website Mầm non (:3002)
cd public_site_mamnon && npm install && npm run build && npm run start

# Website Phổ thông (:3003)
cd public_site_phothong && npm install && npm run build && npm run start
```

---

## 5. Chạy bằng Docker Compose & Pipeline CI/CD (GitHub Actions)

Mặc định (Giai đoạn 1), cấu hình Docker Compose và CI/CD khởi chạy đầy đủ **Website TITKUL Chính (`titkul.vn`) + Website TITKUL Mầm non (`mamnon.titkul.vn`, hoặc bất kỳ domain nào khai báo trong `MAMNON_DOMAIN`) + Hệ thống Sota** (`mariadb`, `sota_api` + giao diện `/sota/`, `social_worker` cho Facebook/Zalo/tác vụ chung, `social_worker_tiktok` chuyên trách TikTok, `public_site_api`, `public_site_react`, `public_site_mamnon` và `nginx`). Riêng website Phổ thông (`public_site_phothong`) đã có sẵn `Dockerfile` nhưng được giữ ở chế độ chờ (`profiles: ["phothong"]`) cho tới khi triển khai Giai đoạn 2.

### Khởi chạy Website Chính + Sota bằng Docker Compose

```bash
cp .env.docker.example .env.docker
# Cập nhật mật khẩu DB, JWT_SECRET, SOCIAL_TOKEN_ENCRYPTION_KEY và MAIN_DOMAIN trong .env.docker

# Cách 1: Tự build và chạy cụm container (Web chính + Sota + 2 worker) tại chỗ
docker compose --env-file .env.docker up -d --build
# Nếu import từ DB gốc Titkul hoặc cập nhật DB đã có sẵn dữ liệu:
docker compose --env-file .env.docker run --rm --no-deps sota_api python scripts/apply_production_migrations.py

# Cách 2: Kéo image đã build sẵn từ GitHub Container Registry (tiết kiệm RAM trên VPS)
docker compose --env-file .env.docker -f docker-compose.yml -f docker-compose.prod.yml pull
docker compose --env-file .env.docker -f docker-compose.yml -f docker-compose.prod.yml up -d mariadb
docker compose --env-file .env.docker -f docker-compose.yml -f docker-compose.prod.yml \
  run --rm --no-deps sota_api python scripts/apply_production_migrations.py
docker compose --env-file .env.docker -f docker-compose.yml -f docker-compose.prod.yml up -d --remove-orphans
```

### Hệ thống CI/CD (`.github/workflows/`)

- **CI ([`.github/workflows/ci.yml`](./.github/workflows/ci.yml)):** Tự động kích hoạt khi `push` hoặc tạo `pull_request` vào `main` / `develop`:
  1. Dựng container `mariadb:11.4` thật, nạp schema gốc (`deploy/sql/000_bootstrap_core_schema.sql`) + toàn bộ migrations `001 → 005`, chạy bộ test tích hợp của `sota_api` và `public_site_api`.
  2. Kiểm tra TypeScript + build SPA `sota_admin` (`../sota/`).
  3. Chạy `typecheck` + `vitest` + `next build` cho Website chính (`public_site_react`).
  4. Kiểm tra `docker compose config` và build thử 3 Docker image chính (`sota-api`, `public-site-api`, `public-site-react`) với bộ nhớ đệm GitHub Actions (`Buildx GHA cache`).
- **CD ([`.github/workflows/cd-deploy.yml`](./.github/workflows/cd-deploy.yml)):** Khi push lên `main` (hoặc bấm chạy thủ công `workflow_dispatch`):
  1. Build và đẩy 3 Docker image (`sota-api`, `public-site-api`, `public-site-react`) gắn tag `latest` + `sha-<commit>` lên **GitHub Container Registry (`ghcr.io`)**.
  2. Tự động SSH vào VPS Production (khi đã cấu hình GitHub Secrets `PROD_SSH_HOST`, `PROD_SSH_USER`, `PROD_SSH_KEY`, `PROD_DEPLOY_PATH`), kéo image mới, chạy migration idempotent `scripts/apply_production_migrations.py` (`001 → 005` + SQL `VIEW` `titkul_public_api_config`) trên DB đang chạy trước khi khởi động container phiên bản mới, sau đó xác minh `/api/health` và cả hai tiến trình `social_worker` + `social_worker_tiktok`.

---

## 6. Triển khai trực tiếp không qua Docker (Tùy chọn trên VPS Linux)

Khi cài trực tiếp trên VPS Ubuntu (khuyến nghị **>= 4 vCPU, 8 GB RAM**, cài sẵn `nginx`, `mariadb-server`, `nodejs`, `python3-venv`, `ffmpeg`):

1. **Biến môi trường khi Build & Start từng web Next.js:**
   - Đặt `PUBLIC_SITE_URL=https://<domain-tương-ứng>` và `PUBLIC_SITE_API_URL=http://127.0.0.1:8102` **trước khi chạy `npm run build`**.
   - Trên `public_site_react`, đặt thêm `TITKUL_PRESCHOOL_URL=https://<domain-mầm-non>`.
2. **Biến môi trường Backend:**
   - `public_site_api/.env`: Đặt `PUBLIC_ALLOWED_ORIGINS` liệt kê đủ cả 3 domain HTTPS và `PUBLIC_SITE_ROOT` trỏ về thư mục gốc chứa `upload/`.
   - `sota_api/.env`: Đặt `APP_ENV=production`, `COOKIE_SECURE=true`, `PUBLIC_BASE_URL`, `API_PUBLIC_BASE_URL`, `SOCIAL_MEDIA_PUBLIC_BASE_URL` và `TRUSTED_ORIGINS` theo domain HTTPS chính thức; cập nhật lại Redirect URI trên Meta / Zalo / TikTok Developers.
3. **Nginx Reverse Proxy:**
   - Truyền đủ `Host`, `X-Real-IP`, `X-Forwarded-For`, `X-Forwarded-Proto`.
   - Mở `client_max_body_size 30M;` và `proxy_read_timeout 180s;` trên domain chạy Sota.
   - Trên domain chính: định tuyến `/api/public/` về `:8102` (hoặc `:3001`), còn `/sota`, `/s/`, `/social-media/` và các `/api/*` quản trị về `:8101`; phục vụ tĩnh `/upload/` trực tiếp từ thư mục `upload/`.
4. **Quản lý tiến trình:** Dùng `systemd` (hoặc `PM2` cho 3 web Next.js + `systemd` cho `sota_api`, `public_site_api` và đúng **1** tiến trình `social_worker`).
