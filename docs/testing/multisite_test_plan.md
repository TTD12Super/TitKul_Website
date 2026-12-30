# Test plan 4 cấp — Đăng tin tức / Case Study lên nhiều website

Phạm vi: chọn website khi tạo bài trong Sota (Web chính / Mầm non / Phổ thông), cột `table_news.sites`,
API public lọc theo `site`, 2 website mới `public_site_mamnon` (:3002) và `public_site_phothong` (:3003).

| Cấp | Mục tiêu | File test | Số ca | Cách chạy |
|---|---|---|---|---|
| 1. Unit | Hàm/logic thuần, không DB | `sota_api/tests/test_multisite_l1_unit.py`<br>`public_site_api/tests/test_multisite_l1_unit.py`<br>`public_site_{mamnon,phothong}/src/lib/site.test.ts` | 15 + 10 + 6×2 | xem mục "Lệnh chạy" |
| 2. Integration | Route API thật + MariaDB thật, dùng bảng shadow | `sota_api/tests/test_multisite_l2_integration.py`<br>`public_site_api/tests/test_multisite_l2_integration.py` | 15 + 16 | |
| 3. System (E2E) | Toàn bộ chuỗi Sota → DB → API public → 3 website đang chạy | `sota_api/tests/test_multisite_l3_system.py` | 10 | cần bật `RUN_SYSTEM_TESTS=1` |
| 4. Acceptance (UAT) | Người dùng thao tác thật trên giao diện | Mục 4 của tài liệu này | 14 | thủ công |

> [!IMPORTANT]
> Test cấp 2 tạo bảng shadow (`CREATE TABLE ... LIKE`) với id ≥ 990000000 và xóa khi xong, không đọc/ghi dữ liệu thật.
> Test cấp 3 ghi tạm vài bài có slug `zz-e2e-ms-<mã ngẫu nhiên>` vào `table_news` thật rồi xóa ở cuối, vì website đang chạy chỉ đọc bảng thật.

---

## 1. Unit

### 1.1 Sota API — `normalize_public_sites()` và cấu hình
| Mã | Ca kiểm tra | Kết quả mong đợi |
|---|---|---|
| UT-SOTA-01 | `"main"` | `"main"` |
| UT-SOTA-02 | `"phothong,mamnon"` | Sắp lại đúng thứ tự chuẩn `"mamnon,phothong"` |
| UT-SOTA-03 | Cả 3 web, thứ tự lộn | `"main,mamnon,phothong"` |
| UT-SOTA-04 | Dạng list `["mamnon","main"]` | `"main,mamnon"` |
| UT-SOTA-05 | Có khoảng trắng, chữ hoa, trùng | Được làm sạch, bỏ trùng |
| UT-SOTA-06 | Chuỗi rỗng | HTTP 400 "chọn ít nhất một website" |
| UT-SOTA-07 | Chỉ toàn dấu phẩy | HTTP 400 |
| UT-SOTA-08 | Có mã lạ `hacker` | HTTP 400, thông báo nêu đúng mã lạ |
| UT-SOTA-09 | Chuỗi kiểu SQL injection | HTTP 400 |
| UT-SOTA-10 | `None`, số, dict, float | HTTP 400 |
| UT-SOTA-11 | Kết quả dài nhất | ≤ 64 ký tự (vừa cột `VARCHAR(64)`) |
| UT-SOTA-12 | Danh sách website | Đúng 3 mã theo thứ tự `main, mamnon, phothong`, có nhãn |
| UT-SOTA-13 | Cờ `sites` trong cấu hình module | Chỉ bật cho `tin-tuc` và `case-study` |
| UT-SOTA-14 | Config gửi cho admin | Có `public_sites` và cờ `sites` |
| UT-SOTA-15 | Sửa config trả về | Không làm hỏng cấu hình gốc (deep copy) |

### 1.2 API public — `news_site_clause()`, `case_study_floor()`
| Mã | Ca kiểm tra | Kết quả mong đợi |
|---|---|---|
| UT-PUB-01 | 3 mã hợp lệ | SQL dùng tham số `%s`, giá trị không bị nối thẳng vào SQL |
| UT-PUB-02 | Mã lạ | HTTP 404 |
| UT-PUB-03 | Gọi trực tiếp bằng Python (không phải chuỗi) | Mặc định `main` |
| UT-PUB-04 | Chưa chạy migration, web chính | Không lọc, hiện như cũ |
| UT-PUB-05 | Chưa chạy migration, web mới | Không trả bài nào (`AND 1=0`) |
| UT-PUB-06 | Regex tham số `site` | Chặn `MAIN`, `main,mamnon`, có khoảng trắng |
| UT-PUB-07 | Lỗi DB khi kiểm tra cột | Trả `False`, không lưu cache kết quả lỗi |
| UT-PUB-08 | Case study web chính | Ẩn bài cũ id < 678 như trước |
| UT-PUB-09 | Case study web mới | Không áp mốc id cũ |
| UT-PUB-10 | Tin tức | Không bao giờ áp mốc id |

### 1.3 Website mới — `site.ts`, `publicApi.ts` (chạy riêng cho mỗi web)
| Mã | Ca kiểm tra | Kết quả mong đợi |
|---|---|---|
| UT-WEB-01 | `SITE_CODE` mặc định | `mamnon` / `phothong` đúng web |
| UT-WEB-02 | Biến môi trường `PUBLIC_SITE_CODE` | Ghi đè được |
| UT-WEB-03 | `getArticles` | URL có `site=<mã web>`, giữ `type`, `page` |
| UT-WEB-04 | `getArticle` (chi tiết) | URL có `site=<mã web>` |
| UT-WEB-05 | `getHome` | URL có `site=<mã web>` |
| UT-WEB-06 | API trả 503 | Ném lỗi, không nuốt lỗi |

## 2. Integration

### 2.1 Sota API + MariaDB (bảng shadow `news`, `seo`, `gallery`)
| Mã | Ca kiểm tra | Kết quả mong đợi |
|---|---|---|
| IT-SOTA-01 | Schema | Có cột `sites`, mặc định `main` |
| IT-SOTA-02 | Tạo bài không gửi `sites` | Lưu `main` |
| IT-SOTA-03 | Tạo bài `"phothong, MAMNON"` | Lưu `mamnon,phothong` |
| IT-SOTA-04 | Tạo case study cho cả 3 web | Lưu `main,mamnon,phothong` |
| IT-SOTA-05 | Tạo bài với `sites` rỗng / lạ / path traversal | HTTP 400, không ghi bản ghi nào |
| IT-SOTA-06 | Sửa `sites` | Đổi đúng, các trường khác giữ nguyên |
| IT-SOTA-07 | Sửa bài không gửi `sites` | Giữ `sites` cũ |
| IT-SOTA-08 | Sửa `sites` thành rỗng | HTTP 400, dữ liệu không đổi |
| IT-SOTA-09 | Lọc danh sách admin theo web | Đúng bài của từng web; không lọc = tất cả |
| IT-SOTA-10 | Lọc theo web không lẫn loại bài | Case study không lọt vào tin tức |
| IT-SOTA-11 | Lọc bằng mã lạ | HTTP 400 |
| IT-SOTA-12 | Dữ liệu cũ có khoảng trắng `main, phothong` | Vẫn lọc đúng |
| IT-SOTA-13 | Nhân bản bài | Bản sao giữ nguyên danh sách web |
| IT-SOTA-14 | Xóa bài | Biến mất khỏi danh sách của mọi web |
| IT-SOTA-15 | `GET /api/admin/module-config` | Trả 3 website và cờ `sites` |

### 2.2 API public + MariaDB (bảng shadow, dữ liệu mẫu 10 bài)
| Mã | Ca kiểm tra | Kết quả mong đợi |
|---|---|---|
| IT-PUB-01 | Không truyền `site` | Giống `site=main` |
| IT-PUB-02..04 | Danh sách tin tức từng web | Đúng tập bài của web chính / Mầm non / Phổ thông |
| IT-PUB-05 | Bài đang ẩn (`hienthi=0`) | Không hiện ở web nào |
| IT-PUB-06 | `total` | Bằng số bài trả về, có trường `site` |
| IT-PUB-07 | Phân trang | Đếm và chia trang theo đúng web, không trùng bài |
| IT-PUB-08 | Case study id < 678 | Chỉ web chính ẩn bài cũ; web mới hiện bình thường |
| IT-PUB-09 | Loại bài khác (hướng dẫn) | Không lọt sang web mới |
| IT-PUB-10 | `site` sai (`hacker`, `MAIN`, injection) | HTTP 422 |
| IT-PUB-11 | Chi tiết bài | 200 ở web đã chọn, 404 ở web không chọn |
| IT-PUB-12 | Chi tiết bài đang ẩn | 404 ở mọi web |
| IT-PUB-13 | Bài liên quan | Chỉ lấy bài cùng web |
| IT-PUB-14 | Trang chủ web mới | Không có sản phẩm, chỉ tin nổi bật của web đó |
| IT-PUB-15 | Trang chủ web chính | Tin nổi bật của web chính |
| IT-PUB-16 | Tài khoản DB public (chỉ đọc) | Đọc được cột `sites` trên bảng thật |

## 3. System (E2E trên hệ thống đang chạy)
| Mã | Kịch bản | Kết quả mong đợi |
|---|---|---|
| ST-01 | Kiểm tra sống | Sota, API public, 3 website đều trả 200 |
| ST-02 | Tạo tin chọn Mầm non + Phổ thông | Hiện ở API, trang `/tin-tuc`, trang chủ và trang chi tiết của 2 web mới; web chính 404 và không liệt kê |
| ST-03 | Đổi web từ Mầm non sang Web chính + Phổ thông | Mầm non mất bài; 2 web kia hiện |
| ST-04 | Ẩn bài đang ở cả 3 web | Mất khỏi cả 3 web |
| ST-05 | Case study cho cả 3 web | Chi tiết 200 ở cả 3; có trong `/case-study` của 2 web mới |
| ST-06 | Xóa bài | 404 ở cả 3 web |
| ST-07 | Sitemap | Bài chỉ có trong sitemap của web được chọn |
| ST-08 | Trang khung của web mới | Các trang giới thiệu, sản phẩm, liên hệ… trả 200 và hiện "Nội dung đang được cập nhật"; `/trang-chu` chuyển về `/`; đường dẫn lạ 404 |
| ST-09 | Sản phẩm của web chính | Web mới không hiện trang sản phẩm (404) |
| ST-10 | Hồi quy web chính và Sota | Các trang chính của titkul và `/sota/` trả 200 |

## 4. Acceptance (UAT — người dùng chạy trên giao diện)

Điều kiện: đăng nhập Sota `http://127.0.0.1:8101/sota/`; 3 web chạy ở :3001, :3002, :3003.

| Mã | Bước thực hiện | Kết quả mong đợi | Kết quả |
|---|---|---|---|
| UAT-01 | Vào **Tin tức → Thêm mới** | Cột phải có khung **"Đăng lên website"** với 3 ô; mặc định chỉ tích **Website chính TITKUL** | ☐ |
| UAT-02 | Bỏ tích hết 3 ô | Hiện chữ đỏ "Chọn ít nhất một website để đăng"; bấm Lưu báo lỗi, không lưu | ☐ |
| UAT-03 | Bấm **"Chọn cả 3 web"** rồi bấm lại | Lần 1 tích cả 3; nút đổi thành "Bỏ chọn tất cả"; lần 2 bỏ hết | ☐ |
| UAT-04 | Tạo tin "UAT Mầm non" chỉ tích **Mầm non**, có ảnh và nội dung, bật Hiển thị | Lưu thành công; trong danh sách bài có nhãn **Mầm non** | ☐ |
| UAT-05 | Mở http://127.0.0.1:3002/tin-tuc và trang chủ :3002 | Thấy "UAT Mầm non" với đúng ảnh; bấm vào xem được chi tiết | ☐ |
| UAT-06 | Mở http://127.0.0.1:3003/tin-tuc và http://127.0.0.1:3001/tin-tuc | Không thấy "UAT Mầm non" | ☐ |
| UAT-07 | Sửa bài, tích thêm **Phổ thông**, Lưu | Danh sách có 2 nhãn; bài hiện trên :3003, vẫn còn trên :3002 | ☐ |
| UAT-08 | Ở danh sách Tin tức, chọn bộ lọc **"Website Mầm non"** | Chỉ còn các bài có nhãn Mầm non; chọn "Tất cả website" hiện lại đủ | ☐ |
| UAT-09 | Tắt **Hiển thị công khai** của bài | Bài biến mất khỏi :3002 và :3003 (tải lại trang) | ☐ |
| UAT-10 | Vào **Case Study → Thêm mới**, tích cả 3 web, Lưu | Bài hiện ở `/case-study` của :3002, :3003 và mở được chi tiết trên cả 3 web | ☐ |
| UAT-11 | Nhân bản một bài đang ở 2 web | Bản sao có đúng 2 nhãn website như bài gốc | ☐ |
| UAT-12 | Xóa các bài UAT | Không còn trên web nào | ☐ |
| UAT-13 | Mở một bài tin tức cũ (trước khi nâng cấp) | Chỉ tích **Website chính**; web chính vẫn hiển thị bài như trước | ☐ |
| UAT-14 | Kiểm tra các module khác (Sản phẩm, Hướng dẫn, Video, Social Studio) | Không có khung "Đăng lên website", hoạt động như cũ | ☐ |

Tiêu chí đạt: 14/14 ca UAT đạt, không có lỗi chặn ở cấp 1–3.

---

## Lệnh chạy

```bash
# Cấp 1 + 2 — Sota API
cd sota_api && .venv/bin/python -m unittest tests.test_multisite_l1_unit tests.test_multisite_l2_integration -v

# Cấp 1 + 2 — API public
cd public_site_api && .venv/bin/python -m unittest tests.test_multisite_l1_unit tests.test_multisite_l2_integration -v

# Cấp 1 — 2 website mới
cd public_site_mamnon && npx vitest run
cd public_site_phothong && npx vitest run

# Cấp 3 — cần Sota :8101, API public :8102 và 3 website :3001/:3002/:3003 đang chạy
cd sota_api && RUN_SYSTEM_TESTS=1 .venv/bin/python -m unittest tests.test_multisite_l3_system -v
```
