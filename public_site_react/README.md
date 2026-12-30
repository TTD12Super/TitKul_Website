# Website TITKUL Chính (`public_site_react`)

Ứng dụng **Next.js 16 (React 19, TypeScript, Tailwind CSS v4)** vận hành website chính thức của Công ty Cổ phần TITKUL (mã định danh trên Sota: `main`).

---

## 1. Cấu trúc các trang chính

- `/` — **Landing Page** tổng quan hệ sinh thái chuyển đổi số giáo dục TITKUL và điều hướng sang các chuyên trang cấp học (`TITKUL_PRESCHOOL_URL`).
- `/trang-chu` (và `/#ve-titkul`) — **Trang chủ & Giới thiệu chính thức** về Công ty Cổ phần TITKUL (thành lập năm 2020, nghiên cứu & sản xuất phần mềm ứng dụng AI, hệ thống quản lý trường học thông minh từ Mầm non đến THPT kết nối CSDL dùng chung Sở GD&ĐT TP.HCM).
- `/san-pham` và `/<slug-sản-phẩm>` — Danh mục & chi tiết giải pháp (*Website Quản Lý Trường Học*, *TITKUL Zalo MiniApp*, *HDSchool*, *H2School*).
- `/case-study` và `/<slug-case-study>` — Hành trình đồng hành offline, thư viện ảnh thực tế và các câu chuyện triển khai thuộc mục **Case Study** (`main`) trên Sota.
- `/tin-tuc` và `/<slug-tin-tức>` — Tin tức & sự kiện được tích chọn xuất bản lên **Web chính** từ Sota (hỗ trợ nội dung Rich HTML và hộp phóng to bộ sưu tập ảnh thực tế).
- `/huong-dan-su-dung` — Thư viện **HDSD Web chính** (`guide-main`) với khối tra cứu tương tác `GuideInteractiveShelf` (tìm kiếm tức thời, lọc theo sản phẩm, đối tượng sử dụng, phân biệt rõ tài liệu PDF và Video).
- `/video`, `/van-ban-phap-ly`, `/lien-he`, `/tim-kiem`, `/phieu-dang-ky`, `/dang-ky-tap-huan`, `/sitemap.xml`, `/ngon-ngu`.

---

## 2. Chạy Local & Kiểm thử

Yêu cầu `public_site_api` đang chạy tại `http://127.0.0.1:8102`:

```bash
cd public_site_react
npm install

# Chế độ phát triển (http://127.0.0.1:3001)
npm run dev

# Kiểm tra kiểu dữ liệu & chạy Unit Test (Vitest)
npm run typecheck
npm test

# Build & chạy bản Production
npm run build
npm run start
```

*(Lệnh `npm run sync-assets` dùng để đồng bộ lại ảnh tĩnh, font và CSS gốc từ thư mục `../assets` và `../deliverables` vào `public/` khi có thay đổi tài nguyên gốc).*

---

## 3. Biến môi trường khi Deploy

Đặt các biến môi trường sau **trước khi chạy `npm run build`** và khi chạy `npm run start`:

| Biến môi trường | Ví dụ Production | Ý nghĩa |
| --- | --- | --- |
| `PUBLIC_SITE_URL` | `https://titkul.vn` | Cấu hình canonical URL, OpenGraph metadata và điều hướng ngôn ngữ. |
| `PUBLIC_SITE_API_URL` | `http://127.0.0.1:8102` | Đích kết nối SSR và Next.js rewrites (`/api/public/*`, `/upload/*`, `/public-media/*`). |
| `TITKUL_PRESCHOOL_URL` | `https://mamnon.titkul.vn` | Liên kết chuyển sang chuyên trang TITKUL Mầm non trên Landing Page. |
