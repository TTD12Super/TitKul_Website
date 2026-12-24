# TITKUL — White-First Tailwind CSS v4 UI Redesign Spec (for Codex)

Deliverable path: `deliverables/titkul-ui-redesign/`
- `index.html` — 9 interactive views styled **>70% pure white (`#FFFFFF`)** with Blue (`#1267CC`), Red (`#ED3447`), and Navy (`#071B43`) used strictly as crisp accents.
- `input.css` — Tailwind CSS v4 source (`@import "tailwindcss"`, `@theme` brand tokens, rotating conic-gradient hairline borders, orbital rings, 3D tilt, shimmer text, light grid/dot patterns).
- `tailwind.css` — Compiled minified CSS (`tailwindcss v4.3.5`, local build, 62K).
- `app.js` — View switcher, 4-product detail switcher (all 20 screens), 3D coverflow modal, **offline photo lightbox** (`[data-lightbox]`), video modal, scroll progress bar, 3D tilt, form validation, Empty State & Mobile `390px` toggles.

> This folder contains the Antigravity prototype and its visual spec. The live site uses the PHP route/data flow in `sources/` and `templates/rebuild/`; integrate the prototype's visual direction into those PHP views while preserving backend contracts. The landing view at `/` remains `templates/rebuild/home.php`, using the shared `templates/rebuild/header.php` used by the public site pages.

---

## 1. Visual System: White-Dominant (>70% White)

| Role | Token | Usage |
| --- | --- | --- |
| Dominant Canvas (>70%) | `#FFFFFF` / `--color-tk-mist` (`#F7F9FC`) | Headers, heroes, sections, cards, footer, modals |
| Structural Accent | `--color-tk-navy` (`#071B43`) | Headings, key labels, small pill accents |
| Brand Accent | `--color-tk-blue` (`#1267CC`) | Primary CTA pills, active tabs, icons, links |
| Energy Accent | `--color-tk-red` (`#ED3447`) | Eyebrow markers, pulsing dots, highlight tags, hover arrows |
| Borders & Dividers | `--color-tk-line` (`#E6ECF4`) | Delicate architectural framing |

---

## 2. Page-by-Page Architecture & Backend Mapping

1. **Trang chủ (`home` — ngắn gọn, súc tích):**
   - White Hero với vòng quỹ đạo xoay nhẹ + nút mở 3D Carousel.
   - Dải marquee trắng mảnh.
   - 4 card tổng quan sản phẩm (`$sanpham_nb` -> link sang `/san-pham` và `/[slug-san-pham]`).
   - 3 card điều hướng nhanh tới **Case Study**, **Giới thiệu**, **Tin tức** + CTA liên hệ.
   - *Không lặp lại toàn bộ landing page dài vì dự án đã có landing page riêng.*

2. **Case Study (`casestudy` — dài, thuần hợp tác thực tế & sự kiện offline, KHÔNG nói về tính năng sản phẩm):**
   - 6 câu chuyện offline xen kẽ trái/phải dùng **100% ảnh hoạt động thật**:
     - `assets/images/titkul/practical/digital-transformation-event.png` (*Ngày hội Chuyển đổi số Phường An Hội Tây, 10/10/2026*)
     - `assets/images/titkul/practical/school-solution-demo.png` (*Trình diễn trực tiếp tại ngày hội STEM & Sáng tạo trong trường*)
     - `assets/images/titkul/practical/school-training.png` (*Buổi tập huấn trực tiếp cùng tập thể giáo viên*)
     - `assets/images/titkul/practical/titkul-solutions-booth.png` (*Gian hàng trải nghiệm ngoài trời tại TP.HCM*)
     - `assets/images/titkul/practical/titkul-display-team.png` (*Gặp gỡ đại biểu & đối tác công nghệ tại sự kiện*)
     - `assets/images/titkul/dangky-side.webp` (*Không gian triển lãm Công ty Cổ phần TITKUL*)
   - Quy trình hợp tác thực tế 4 bước.
   - Khu vực **Mạng lưới các trường học hợp tác** bind trực tiếp tới `$casestudy` / `$doitac` (**không bịa tên trường hay số liệu giả**).
   - **Thư viện ảnh Offline tương tác** (bấm vào ảnh để phóng to qua modal lightbox).

3. **Giới thiệu (`static` — dài, chi tiết, trắng chủ đạo):**
   - Hero trắng + con dấu SVG xoay `EST. 2020 • TITKUL • EDTECH`.
   - Bảng thông tin xác thực (`2020`, `Phần mềm · AI · AIoT`, `572/14B Âu Cơ, P. Bảy Hiền, TP.HCM`, `(028) 7778.7972`, `support@titkul.com`).
   - Tầm nhìn · Sứ mệnh · Giá trị cốt lõi (card viền beam xoay).
   - Timeline hành trình phát triển từ 2020 đến nay.
   - 4 trụ cột năng lực (Phần mềm, AI, AIoT, Đồng hành vận hành).
   - Không gian văn hóa thực tế & khu vực Hồ sơ năng lực / Văn bản pháp lý (`$static` tại `/van-ban-phap-ly`).

4. **Tin tức (`news` — giữ nguyên bố cục gốc `HEAD:templates/news/news_tpl.php`):**
   - Header trắng thoáng + pattern dot nhẹ.
   - **Hero Bento gốc**: 1 bài nổi bật lớn bên trái (`lg:col-span-7`) + 2 bài phụ xếp dọc bên phải (`lg:col-span-5`).
   - **Lưới 3 cột** bài viết tiếp theo + **phân trang (`$paging`)** sạch sẽ bên dưới.

5. **Chi tiết sản phẩm (`product-detail` — 4 trang giới thiệu hoàn chỉnh cho từng sản phẩm):**
   - Mỗi sản phẩm (**Website Quản Lý**, **HDSchool**, **H2School**, **Zalo MiniApp**) có đầy đủ 12 section riêng biệt, **map 1:1 tới biến backend trong `sources/product.php` & `templates/rebuild/product.php`**:
     1. Hero sản phẩm (`$row_detail['ten'.$lang]`, `mota`, `masp`, hero visual tách khung desktop/phone)
     2. Thanh jump-link nhanh tới từng phần
     3. Tổng quan & Đối tượng phù hợp (`$row_detail['noidung'.$lang]`)
     4. Các chức năng chính 4 cột (`$chucnang_items`)
     5. Bộ ảnh giao diện thực tế có lightbox phóng to (`$hinhanhsp` / `tk_site_demo_images()`)
     6. Tính năng nổi bật đánh số 2 cột (`$tinhnangsp_items`)
     7. Giá trị mang lại + ảnh minh họa (`$loiich_items`)
     8. Luồng triển khai 4 bước
     9. Tài liệu hướng dẫn (`$hdsd_article`) & Video trải nghiệm (`$video_sp`)
     10. Accordion Hỏi đáp nhanh (FAQ)
     11. Sản phẩm liên quan trong hệ sinh thái (`$product`)
     12. CTA đăng ký tư vấn / demo riêng cho sản phẩm đó (`lien-he`)

6. **Các trang phụ còn lại:**
   - `/san-pham` (`products`), `/[slug-bai-viet]` (`news-detail`), `/video` (`video`), `/lien-he` (`contact` — giữ nguyên toàn bộ `name` của field POST: `ten`, `dienthoai`, `email`, `diachi`, `tieude`, `noidung`, `linhvuc[]`, `recaptcha_response_contact`, `g-recaptcha-response`, `submit-contact`).

---

## 3. Rebuild Tailwind Command

```bash
./node_modules/.bin/tailwindcss -i deliverables/titkul-ui-redesign/input.css -o deliverables/titkul-ui-redesign/tailwind.css --minify
```
