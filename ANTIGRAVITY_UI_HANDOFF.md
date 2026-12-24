# TITKUL — Bản bàn giao UI cho Antigravity

Tài liệu này tóm tắt cấu trúc code hiện tại và phạm vi thiết kế lại giao diện. Antigravity dùng nó để đề xuất UI; sau khi chốt thiết kế, Codex sẽ triển khai vào PHP template.

## Mở đúng thư mục dự án

Trong Antigravity, chọn **Open Folder** và mở nguyên thư mục dự án:

`/Users/trantrungdung/Documents/ChatGPT/Titkul`

File này nằm ngay ở project root. Cấu trúc thư mục có bản tóm tắt tại [docs/antigravity-reference/project-structure.txt](docs/antigravity-reference/project-structure.txt). Bộ ảnh mới của Website, HDSchool và MiniApp được lưu trong `assets/images/titkul/section-4/`. Ảnh tham chiếu H2School còn ở `docs/antigravity-reference/all-user-images/H2School/`. Mở [gallery tổng hợp](docs/antigravity-reference/ui-reference.html) để xem ảnh và bảng màu.

```text
Titkul/
├── index.php                         # Front controller
├── ajax/                             # AJAX endpoints
├── assets/
│   ├── css/                          # CSS; titkul-rebuild.css là UI mới
│   ├── fonts/                        # Font local
│   └── images/titkul/section-4/      # Bộ ảnh sản phẩm mới
├── libraries/                        # Router, database wrapper, SEO, mail, helpers
├── sources/                          # Backend lấy dữ liệu theo route/source
├── sota/                             # Trang quản trị riêng
├── templates/
│   ├── layout/                       # SEO head và layout dùng chung
│   └── rebuild/                      # Các PHP view công khai mới
├── upload/                           # Tệp upload runtime hiện có
├── docs/antigravity-reference/       # Bảng màu, gallery ảnh, project map
└── ANTIGRAVITY_UI_HANDOFF.md         # Brief và prompt này
```

Mở đúng thư mục này giúp Antigravity đọc được source, toàn bộ cấu trúc liên quan và ảnh tham chiếu. Giữ nguyên `libraries/config.php` cùng dữ liệu trong `upload/`; không chép credential, cache, log hoặc dữ liệu upload vào prototype/deliverable.

## 1. Tổng quan dự án

- Website TITKUL dùng **PHP thuần theo cấu trúc front controller**, không phải React.
- `index.php` khởi tạo cấu hình, database và router, sau đó nạp `templates/index.php`.
- `libraries/router.php` chọn route, `$source`, `$template`, `$type` và nạp file xử lý trong `sources/`.
- `sources/*.php` lấy dữ liệu từ MySQL, chuẩn bị biến cho view và xử lý SEO. `templates/` hiển thị dữ liệu.
- Trang quản trị nằm riêng trong `sota/`; không nằm trong phạm vi thiết kế lại website công khai.
- Giao diện công khai đang được tách sang PHP template mới trong `templates/rebuild/`, với stylesheet riêng `assets/css/titkul-rebuild.css`.

## 2. Luồng render cần giữ

```text
URL
  -> index.php
  -> libraries/router.php
  -> sources/{source}.php       (query dữ liệu, SEO, form)
  -> templates/index.php        (shell công khai hoặc shell tương thích)
  -> templates/rebuild/*.php    (view mới cho website công khai)
```

Antigravity chỉ đề xuất thay đổi cho presentation: bố cục, màu sắc, typography, component và hiệu ứng. Giữ nguyên route, source xử lý, tên biến dữ liệu, tên field form, SEO, phân trang và cơ chế upload hiện tại. Không viết lại backend, không đổi schema database và không chuyển dự án sang framework khác.

## 3. Các route công khai

| Route | Mục đích | View mới |
| --- | --- | --- |
| `/` | Trang chủ / landing | `templates/rebuild/home.php` |
| `/san-pham` | Danh sách sản phẩm | `templates/rebuild/product.php` |
| Slug sản phẩm | Chi tiết sản phẩm | `templates/rebuild/product.php` |
| `/tin-tuc` | Danh sách tin | `templates/rebuild/news.php` |
| Slug bài viết | Chi tiết tin/bài | `templates/rebuild/news.php` |
| `/case-study` | Câu chuyện triển khai | `templates/rebuild/news.php` |
| `/tinh-nang-noi-bat` | Tính năng | `templates/rebuild/news.php` |
| `/huong-dan-su-dung` | Hướng dẫn | `templates/rebuild/news.php` |
| `/dich-vu`, `/du-an` | Dịch vụ, dự án | `templates/rebuild/news.php` |
| `/gioi-thieu-titkul`, `/van-ban-phap-ly` | Trang tĩnh | `templates/rebuild/static.php` |
| `/lien-he` | Thông tin và form liên hệ | `templates/rebuild/contact.php` |
| `/video` | Thư viện video | `templates/rebuild/video.php` |

Router còn có trang tìm kiếm, giỏ hàng, đăng nhập/tài khoản và các form độc lập. Chúng không phải màn hình marketing trong yêu cầu UI này; không làm hỏng route hoặc template tương ứng.

## 4. Hợp đồng dữ liệu từ backend

Tên field thực tế có hậu tố ngôn ngữ như `tenvi`, `motavi`, `noidungvi`.

### Trang chủ — `sources/index.php`

Các biến chính gồm `$gioithieu`, `$sanpham_nb`, `$tintuc`, `$dichvu`, `$video`, `$huongdan`, `$tinhnang`, `$casestudy`, `$casestudy_stats`, `$casestudy_quote`, `$slider`, `$doitac`, `$kh` và `$logo`.

### Tin tức / bài viết — `sources/news.php`

Các biến chính gồm `$row_detail`, `$news`, `$hinhanhtt`, `$video_tinhnang`, `$banner_tinhnang`, `$cs_stats`, `$cs_quote`, `$paging`, `$mota_page`, `$noidung_page`, `$title_cat`, `$type`.

### Sản phẩm — `sources/product.php`

Các biến chính gồm `$row_detail`, `$product`, `$hinhanhsp`, `$chucnang_items`, `$tinhnangsp_items`, `$loiich_items`, `$hdsd_article`, `$video_sp`, `$paging`, `$mota_page`, `$noidung_page`, `$seopage_product`.

### Trang tĩnh — `sources/static.php`

Các biến chính gồm `$static`, `$seopage`, `$banner`, `$mota_page`, `$breadcrumbs`.

### Liên hệ — `sources/contact.php`

Ngoài thông tin trang, source nhận POST field `ten`, `dienthoai`, `email`, `diachi`, `tieude`, `noidung`, `linhvuc[]`, `recaptcha_response_contact`, `g-recaptcha-response` và nút `submit-contact`. Giữ nguyên `name` của các field và luồng submit.

### Video — `sources/video.php`

Các biến chính gồm `$video`, `$total`, `$paging`, `$seopage`, `$title_crumb`.

Không đưa số liệu minh họa vào UI như thể đó là số liệu backend. Nếu dữ liệu trống, thiết kế trạng thái rỗng rõ ràng.

## 5. Tài sản giao diện

- Ảnh sản phẩm mới: `assets/images/titkul/section-4/hd-school/`
- Ảnh H2School: `assets/images/titkul/section-4/h2school/`
- Ảnh MiniApp: `assets/images/titkul/section-4/miniapp/`
- Ảnh website quản lý trường học: `assets/images/titkul/section-4/website-quan-ly-truong-hoc/`
- Ảnh hoạt động, minh họa khác: `assets/images/titkul/practical/` và `assets/images/titkul/case-studies/`
- Logo fallback: `assets/images/titkul/titkul-company-logo.png`
- Font local hiện có: `assets/fonts/SFProDisplay-*.woff2`

Ưu tiên ảnh mới trong các thư mục trên. Không lấy ảnh cũ của HDSchool, H2School, MiniApp hoặc website quản lý làm ảnh giao diện mới.

### Bảng màu cụ thể

![Bảng màu TITKUL](docs/antigravity-reference/palette.svg)

- Navy nền/chữ mạnh: `#071B43`
- Xanh thương hiệu/nút chính: `#1267CC`
- Đỏ nhấn: `#ED3447`
- Trắng: `#FFFFFF`
- Nền phụ sáng: `#F4F7FB`
- Chữ nội dung: `#101A2E`

### Ảnh website và app mới

Các ảnh dưới đây dùng bộ mới cho Website, HDSchool và MiniApp cùng ảnh tham chiếu H2School hiện có. Mở [gallery đầy đủ](docs/antigravity-reference/ui-reference.html) để xem ảnh.

| Website quản lý | HDSchool | H2School | MiniApp |
| --- | --- | --- | --- |
| ![Website quản lý trường học](assets/images/titkul/section-4/website-quan-ly-truong-hoc/website-new-03.jpeg) | ![HDSchool](assets/images/titkul/section-4/hd-school/hd-school-01.jpeg) | ![H2School](docs/antigravity-reference/all-user-images/H2School/01-brand-phone.png) | ![MiniApp](assets/images/titkul/section-4/miniapp/miniapp-new-01.webp) |

Antigravity cần xem ảnh website desktop để nhận ra các màn hình dashboard, thực đơn, sổ bé ngoan và điểm danh; ảnh app để phân biệt luồng HDSchool, H2School và MiniApp. Dùng chúng làm tư liệu visual storytelling và component reference. Dữ liệu cá nhân hiển thị trong ảnh chỉ là nội dung tham khảo của màn hình, không chép sang prototype mới; dùng dữ liệu mẫu thay thế.

## 6. Hướng thiết kế

- Ba màu chủ đạo: trắng, xanh TITKUL và đỏ nhấn.
- Phong cách: tối giản, sang trọng, có thứ bậc chữ rõ và kể chuyện bằng hình ảnh sản phẩm/trường học.
- Thiết kế desktop và mobile; header, footer, card, nút, form và trạng thái tương tác phải cùng một hệ thống.
- Hiệu ứng nhẹ, mượt; không làm chậm thao tác hoặc che nội dung; tôn trọng `prefers-reduced-motion`.
- Giữ nội dung do backend trả về. Không tự tạo số liệu, khách hàng, chứng nhận hoặc tính năng chưa có trong code.

## 7. Prompt có thể gửi cho Antigravity

```text
Bạn đang thiết kế lại UI website TITKUL. Hãy đọc ANTIGRAVITY_UI_HANDOFF.md và xem code PHP hiện tại để hiểu route, data contract và các ảnh sản phẩm mới.

Hãy đề xuất một hệ giao diện hoàn chỉnh cho website công khai: landing, danh sách/chi tiết sản phẩm, danh sách/chi tiết tin tức và case study, trang tĩnh, liên hệ, video. Dùng phong cách tối giản, sang trọng, visual storytelling; màu chính trắng, xanh TITKUL, đỏ nhấn. Thiết kế desktop 1440px và mobile 390px, có responsive behavior, menu mobile, trạng thái hover/focus, empty state, form state và motion nhẹ.

Yêu cầu bắt buộc:
1. Chỉ thiết kế presentation. Không sửa PHP source, router, database, API, tên biến hoặc form field.
2. Giữ toàn bộ dữ liệu backend đang trả về và bố trí dữ liệu đó vào UI; không bịa metric, chức năng hay nội dung.
3. Dùng các ảnh mới trong `assets/images/titkul/section-4/` cho HDSchool, MiniApp và website quản lý trường học. Xem ảnh cùng H2School tại `docs/antigravity-reference/ui-reference.html`; không dùng lại ảnh cũ của ba sản phẩm đã thay.
4. Tạo màn hình/spec đủ rõ để Codex triển khai trong templates/rebuild/*.php và assets/css/titkul-rebuild.css.
5. Trả lại: mockup hoặc prototype có thể xem, ảnh desktop/mobile cho từng mẫu trang, design tokens, component inventory, interaction notes và map từng component tới biến backend.
6. Đừng ghi đè code hiện có. Nếu cần prototype, đặt riêng trong thư mục deliverable mới và báo đường dẫn.
7. Mở toàn bộ project root ở trên để xem cấu trúc và assets. Bảng hình ảnh và palette nằm trong `docs/antigravity-reference/`.
```

## 8. File hiện tại liên quan tới UI

- Shell và chọn template: `templates/index.php`
- Landing: `templates/rebuild/home.php`
- Tin tức: `templates/rebuild/news.php`
- Sản phẩm: `templates/rebuild/product.php`
- Trang tĩnh: `templates/rebuild/static.php`
- Liên hệ: `templates/rebuild/contact.php`
- Video: `templates/rebuild/video.php`
- Header/footer/helpers/scripts: các file cùng thư mục `templates/rebuild/`
- CSS: `assets/css/titkul-rebuild.css`
- Tailwind CSS v4 utilities from the Antigravity prototype: `assets/css/titkul-antigravity.css`
- The public PHP shell loads the Tailwind build before the live-site component stylesheet. The `/` route remains the landing page in `templates/rebuild/home.php`; `templates/rebuild/header.php` is shared across the public marketing routes.

