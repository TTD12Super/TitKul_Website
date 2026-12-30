# TITKUL Phổ thông

Website vệ tinh của TITKUL, cùng cấu trúc với `public_site_react` (website chính).

- Mã website trong Sota: `phothong`
- Chạy: `npm install && npm run build && npm run start` → http://127.0.0.1:3003
- Dùng chung API `public_site_api` (mặc định http://127.0.0.1:8102, đổi bằng biến `PUBLIC_SITE_API_URL`).
- Khi deploy, đặt `PUBLIC_SITE_URL=https://<tên miền>` để sitemap/canonical đúng.

## Nội dung lấy từ Sota
Chỉ **Tin tức** (`/tin-tuc`) và **Case Study** (`/case-study`), cùng trang chi tiết `/<slug>`.
Trong Sota, khi tạo/sửa tin tức hoặc case study, tích ô **"Website Phổ thông"** ở mục *Đăng lên website*.

## Phần để trống, chỉnh giao diện sau
- Trang chủ: `src/components/SiteHomePage.tsx`
- Các trang khác (giới thiệu, sản phẩm, liên hệ, ...): `src/components/SitePlaceholderPage.tsx`
- Header / footer: `src/components/RebuildHeader.tsx`, `src/components/SiteFooter.tsx`
- Tên và mô tả website: `src/lib/site.ts`
