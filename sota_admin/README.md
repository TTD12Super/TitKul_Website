# Giao diện Quản trị Sota Admin (`sota_admin`)

Ứng dụng Single-Page Application (SPA) xây dựng bằng **React 19**, **TypeScript**, **Vite 6** và **Tailwind CSS**, cung cấp giao diện quản trị tập trung cho toàn bộ hệ sinh thái 3 website TITKUL và hệ thống đăng bài/giám sát mạng xã hội.

---

## 1. Các phân hệ chính trên giao diện

- **Bảng điều khiển (Dashboard):** Thống kê truy cập, nội dung và thông báo hệ thống.
- **Quản lý Sản phẩm & Danh mục:** Sản phẩm, danh mục nhiều cấp, album ảnh/video sản phẩm, đánh giá sao và SEO.
- **Quản lý Bài viết đa Website:**
  - *Tin tức:* Tích chọn website xuất bản (**Web chính**, **Mầm non**, **Phổ thông**), trình soạn thảo Rich HTML (tương thích dữ liệu CKEditor), kéo thả nhiều ảnh vào *Bộ sưu tập / Tài liệu đính kèm*.
  - *3 chuyên mục Case Study độc lập:* **Case Study** (Web chính), **Case Study Mầm non**, **Case Study Phổ thông** (hỗ trợ số liệu nổi bật, trích dẫn nhận xét và album ảnh triển khai).
  - *3 chuyên mục HDSD độc lập:* **HDSD Web chính**, **HDSD Mầm non**, **HDSD Phổ thông** (chọn sản phẩm, đối tượng sử dụng, tải PDF trực tiếp hoặc nhập link tài liệu/video).
- **Social Studio (4 nền tảng) & Giám sát hoạt động MXH:**
  - Đăng bài chung đa kênh và trình soạn riêng cho **Facebook Fanpage**, **Zalo OA**, **Zalo cá nhân (QR)** và **TikTok** (hỗ trợ kéo thả sắp xếp ảnh, đăng video multipart, reshape kích thước chuẩn TikTok, chọn nhạc/CML, xem trước bố cục bài đăng thật và xem trước thẻ link đính kèm).
  - Đồng bộ ngược nội dung từ MXH về Sota, lọc & dọn bài đã xóa từ xa, thu gọn/mở rộng khung lịch sử bài đăng và thanh menu bên trái.
  - Trang **Giám sát hoạt động MXH** (`/social-monitor`): Biểu đồ đường thẳng theo khoảng thời gian `Từ ngày → Đến ngày` cho lượt tương tác và cảm xúc trên từng bài viết / nền tảng.
- **Kho Media, Watermark, Hộp thư Liên hệ/Đăng ký, Đơn hàng, OneSignal & Tài khoản phân quyền.**

---

## 2. Phát triển & Build bản Production

### Chạy chế độ phát triển (Vite Dev Server)

Yêu cầu `sota_api` đang chạy tại `http://127.0.0.1:8101`:

```bash
cd sota_admin
npm install
npm run dev
```

Mở `http://127.0.0.1:5173` (Vite tự động proxy `/api` sang `http://127.0.0.1:8101`, có thể đổi bằng biến `SOTA_API_PROXY_TARGET`).

### Build bản chính thức vào `../sota/`

```bash
cd sota_admin
npm run build
```

Lệnh `npm run build` kiểm tra TypeScript (`tsc -b`) và đóng gói toàn bộ tài nguyên tĩnh trực tiếp vào thư mục [`../sota/`](../sota), được `sota_api` phục vụ ngay tại `http://127.0.0.1:8101/sota/`.
