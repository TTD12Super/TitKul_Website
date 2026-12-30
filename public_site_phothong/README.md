# Website TITKUL Phổ thông (`public_site_phothong`)

Chuyên trang giới thiệu giải pháp chuyển đổi số và quản lý trường học thông minh dành cho khối **Tiểu học, THCS và THPT** của Công ty Cổ phần TITKUL (mã định danh trên Sota: `phothong`), xây dựng bằng **Next.js 16 (React 19, TypeScript, Tailwind CSS v4)**.

---

## 1. Kết nối dữ liệu với Hệ thống Sota

- **Tin tức (`/tin-tuc` & `/<slug>`):** Hiển thị các bài tin tức được tích chọn xuất bản lên **Website Phổ thông** (`site=phothong`) trên Sota.
- **Case Study Phổ thông (`/case-study` & `/<slug>`):** Kết nối **API riêng hoàn toàn** `/api/public/phothong/case-studies` (tương ứng mục **Quản lý bài viết → Case Study Phổ thông** trên Sota, tách biệt với Web chính và Web Mầm non).
- **Hướng dẫn sử dụng (`/huong-dan-su-dung`):** Đọc trực tiếp từ mục **HDSD Phổ thông** (`guide-phothong`) trên Sota thông qua `/api/public/site-guides?site=phothong` (`PhothongGuidePage.tsx`), hỗ trợ xem/tải cả tệp PDF tải lên Sota lẫn liên kết tài liệu & video.
- **Các phân hệ khác:** Trang chủ, Sản phẩm (`/san-pham`), Giới thiệu, Video (`/video`), Văn bản pháp lý (`/van-ban-phap-ly`), Liên hệ (`/lien-he`) và biểu mẫu đăng ký đồng bộ trực tiếp về hộp thư Sota.

---

## 2. Chạy Local & Kiểm thử

Yêu cầu `public_site_api` đang chạy tại `http://127.0.0.1:8102`:

```bash
cd public_site_phothong
npm install

# Chế độ phát triển (http://127.0.0.1:3003)
npm run dev

# Kiểm tra kiểu dữ liệu & chạy Unit Test (Vitest)
npm run typecheck
npm test

# Build & chạy bản Production
npm run build
npm run start
```

---

## 3. Biến môi trường khi Deploy

Đặt trước khi chạy `npm run build` và khi chạy `npm run start`:

- `PUBLIC_SITE_URL=https://<domain-phổ-thông>` (ví dụ `https://phothong.titkul.vn`)
- `PUBLIC_SITE_API_URL=http://127.0.0.1:8102`
