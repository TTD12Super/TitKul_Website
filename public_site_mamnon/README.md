# Website TITKUL Mầm non (`public_site_mamnon`)

Chuyên trang giới thiệu giải pháp công nghệ dành riêng cho **Trường Mầm non** của Công ty Cổ phần TITKUL (mã định danh trên Sota: `mamnon`), xây dựng bằng **Next.js 16 (React 19, TypeScript, Tailwind CSS v4)**.

---

## 1. Điểm nhấn Thiết kế & Trải nghiệm

- **Hành trình khám phá thế giới tự nhiên 3 tầng (`Bầu trời → Mặt đất → Lòng đất`):**
  - **Tầng Bầu trời (`+120m` — `LivingSkyDiorama`):** Mặt trời tỏa nắng, mây trôi nhiều lớp, đàn chim bay lượn, khinh khí cầu cùng khu vực Hero và Giới thiệu TITKUL (`#gioi-thieu-titkul`).
  - **Tầng Mặt đất (`0m` — `LivingMeadowDiorama`):** Đồi cỏ đồng quê, núi đá vôi, cối xay gió, hồ sen, đoàn cô trò tới trường, đàn trâu & em bé đội nón lá, kết hợp khu vực **Sản phẩm Mầm non** (*Website Quản Lý Trường Mầm Non* & *Zalo MiniApp*), **Lợi ích 3 phía** (*Nhà trường – Cô giáo – Phụ huynh*) và **Khu rừng kể chuyện**.
  - **Tầng Lòng đất pha lê (`-24m` — `LivingUndergroundDiorama`):** Rễ cây cổ thụ, lồng đèn đom đóm, tinh thể lấp lánh và đường hầm chuột chũi đội đèn, kết hợp **Bảng tin Mầm non**, **Rạp chiếu phim tí hon**, **Góc học tập của Cú Mèo (HDSD)**, **Hòm thư Liên hệ** và **Ngôi làng hoàng hôn (Footer)**.
- **Hệ thống UI & Hoạt họa riêng biệt:** Nút bấm đồ chơi 3D / bảng gỗ / đám mây (`PlayfulButton`), hệ thống nhân vật hoạt hình (`AnimatedMascot`), hỗ trợ đầy đủ `prefers-reduced-motion` và tối ưu hiển thị trên cả Desktop, Tablet lẫn Mobile (`320px+`).

---

## 2. Kết nối dữ liệu độc lập với Sota

- **Tin tức (`/tin-tuc`):** Hiển thị các bài tin có tích chọn **Website Mầm non** (`site=mamnon`) trên Sota.
- **Case Study Mầm non (`/case-study`):**
  - Gồm 4 câu chuyện thực tế bậc Mầm non trình bày cuộn dọc xen kẽ + quy trình đồng hành 4 bước + thư viện ảnh thực tế Mầm non (có Lightbox phóng to).
  - Kết nối **API riêng hoàn toàn** `/api/public/mamnon/case-studies` (quản lý tại mục **Case Study Mầm non** trên Sota, không trộn lẫn với Case Study Web chính hay Phổ thông).
- **Hướng dẫn sử dụng (`/huong-dan-su-dung`):** Đọc từ mục **HDSD Mầm non** (`guide-mamnon`) trên Sota và tự động lọc chỉ giữ tài liệu dành cho bậc Mầm non.
- **Sản phẩm (`/san-pham`):** Chỉ trình bày nhóm giải pháp dành cho trường mầm non (*Website Mầm non* / *H2School* & *Zalo MiniApp*).

---

## 3. Chạy Local & Kiểm thử

Yêu cầu `public_site_api` đang chạy tại `http://127.0.0.1:8102`:

```bash
cd public_site_mamnon
npm install

# Chế độ phát triển (http://127.0.0.1:3002)
npm run dev

# Kiểm tra kiểu dữ liệu & chạy Unit Test (Vitest)
npm run typecheck
npm test

# Build & chạy bản Production
npm run build
npm run start
```

---

## 4. Biến môi trường khi Deploy

Đặt trước khi chạy `npm run build` và khi chạy `npm run start`:

- `PUBLIC_SITE_URL=https://<domain-mầm-non>` (ví dụ `https://mamnon.titkul.vn`)
- `PUBLIC_SITE_API_URL=http://127.0.0.1:8102`
