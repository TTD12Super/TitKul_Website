# Đối chiếu Sota PHP và FastAPI

## Phạm vi đã triển khai

Giao diện PHP được giữ theo yêu cầu. `sota/assets/js/api-bridge.js` chuyển các thao tác nghiệp vụ được ánh xạ sang API; PHP tiếp tục dựng màn hình và biểu mẫu.

| Nhóm | Năng lực FastAPI hiện có | Điều kiện hoặc giới hạn |
| --- | --- | --- |
| elFinder | Mở thư mục/cây, tìm, xem thông tin, tải lên/tải xuống, tạo tệp/thư mục, đổi tên, nhân bản, copy/move giữa ổ cục bộ và FTP, xóa, khôi phục, `put`, `chmod`, xem kích thước/chiều ảnh, resize, ZIP/TAR/GZIP/BZIP2/XZ. Giao diện và hash vẫn là elFinder 2.x. | FTP/FTPS chỉ được gắn trong phiên quản trị, credential lưu trong RAM tối đa 2 giờ; mặc định yêu cầu FTPS hoặc host nằm trong allowlist. Giới hạn 25 MB cho upload, 100 MB/2.000 mục cho duyệt sao chép và archive. Tệp HTML/PHP và executable web bị chặn trong thư mục upload. |
| Gallery và photo manager | Giữ scope Sota (`com/type/kind/val/idc` hoặc `draft_hash`), upload, metadata, sắp xếp, xóa đơn/lô, gắn ảnh tạm và quản lý `photo`. | Kiểm tra loại tệp và chữ ký/container, gồm PDF, DOC/DOCX, XLS/XLSX, PPT/PPTX, ZIP/RAR, MP4/WEBM/MOV. |
| Nội dung và CKEditor | Lưu sản phẩm/tin, taxonomy, trang tĩnh, SEO/cấu hình; kiểm tra slug, trạng thái, STT, copy/xóa; đồng bộ CKEditor trước khi gửi form; Browse Server dùng connector FastAPI. | PHP vẫn hiển thị các màn hình; thao tác ghi/AJAX đã được bridge mới tiếp quản theo mapping. |
| Đơn hàng | Danh sách/lọc, xem chi tiết và sản phẩm, cập nhật, xóa đơn/lô; khi xóa đơn thì xóa dòng chi tiết liên quan. | Cần đăng nhập quản trị hợp lệ. |
| Địa điểm | API danh sách tỉnh/huyện/xã/đường theo cấp cha; các form lưu city, district, wards, street đi qua FastAPI. | Danh mục phụ thuộc schema Sota đang có trong DB. |
| Tài khoản và phân quyền | CRUD admin/member, bật/tắt, đổi mật khẩu, nhóm quyền và danh sách quyền. Bảo vệ tài khoản gốc, tài khoản đang đăng nhập và quản trị viên đang hoạt động cuối cùng. | Form vẫn do PHP dựng. Mật khẩu mới dùng PBKDF2 cho FastAPI và hash tương thích PHP sau khi đặt được khóa ổn định. |
| OneSignal | Cấu hình App ID/REST key, gửi thông báo từ bản ghi Sota. Credential được mã hóa khi lưu và chỉ trả trạng thái/key đã che. | Cần App ID và REST API key hợp lệ của người dùng để gửi thực tế. |
| AI | Cho chọn OpenAI, Google, Anthropic hoặc OpenAI-compatible; nhập key, model và base URL tùy nhà cung cấp; model được tải từ provider. Bài viết/sản phẩm được lọc HTML trước khi trả về. | Cần key hợp lệ của nhà cung cấp để gọi. Key mã hóa khi lưu, không trả nguyên văn về trình duyệt. |

## Bảo vệ đã thêm

- API quản trị xác thực session/token và kiểm tra role. CORS/CSRF giới hạn theo origin tin cậy.
- AI và OneSignal secrets được mã hóa AES-GCM trong `sota_api/.runtime`; quyền file được giới hạn cho tài khoản chạy API.
- FTP chặn host nội bộ nếu chưa khai báo allowlist, giới hạn số mục/dung lượng, kiểm tra tên tệp và từ chối tệp executable web.
- elFinder chỉ dùng thư mục local gốc được cấu hình, chặn symlink, path traversal và mục ẩn.
- `local-router.php` không phục vụ `sota_api/` hoặc đường dẫn ẩn; `.htaccess` cũng từ chối truy cập thư mục này khi chạy Apache.
- Xóa/tắt tài khoản không thể loại bỏ admin đang dùng cuối cùng. Bulk delete được giới hạn tối đa 200 bản ghi.

## Kết quả kiểm thử BE local

- Đã chạy API local với database đang cấu hình trong `.env`. Đã kiểm tra xác thực, profile, đổi mật khẩu, logout, CRUD đơn/lô có dữ liệu thử cho địa điểm, tài khoản, nhóm quyền, sản phẩm/tin, danh mục, inbox, đơn hàng, gallery/photo/media, watermark và các trang tĩnh/SEO. Dữ liệu nghiệp vụ và file thử đã được dọn sau mỗi lượt.
- Hai lỗi runtime được phát hiện và sửa khi test: danh sách tài khoản admin/member trả 500 vì khởi tạo bộ lọc sai; cập nhật member truy vấn cột `role` không tồn tại trong bảng member. Đã kiểm tra lại hai luồng sau khi sửa.
- Đã chạy các lệnh elFinder trên thư mục local: tạo/đổi tên/copy/di chuyển, upload/tải xuống, tìm, archive/extract, thùng rác/khôi phục, resize và các kiểm tra đường dẫn/quyền. Giao diện quản trị PHP chưa được kiểm thử bằng trình duyệt trong lượt này.
- Import/export thật của sản phẩm vẫn tắt (`SOTA_PRODUCT_IMPORT_ENABLED=false`, `SOTA_PRODUCT_EXPORT_ENABLED=false`) vì `.env` hiện trỏ tới DB ngoài máy thử; chưa chạy export hoặc ghi dữ liệu trên DB này. Import nhận `.xls` và `.xlsx`; đã chạy thử cả hai ở chế độ kiểm tra mặc định và xác nhận dự kiến thêm một dòng mà không ghi DB. Import/export bảng chung cũng tắt do allowlist đang rỗng.
- Biên dịch ngôn ngữ đã bật riêng trong `.env` local, không mở CRUD ngôn ngữ trên DB đang cấu hình. API đã biên dịch 163 dòng thành `langvi.php` và `langen.php`; cả hai tệp qua kiểm tra cú pháp PHP. Thêm/sửa/xóa dòng dịch vẫn đi qua PHP cũ.
- Cấu hình website đọc được qua API và form PHP đã được nối tới endpoint lưu FastAPI. Ghi bị khóa bằng `SOTA_SITE_SETTINGS_WRITE_ENABLED=false` cho tới khi dùng DB thử riêng; đã xác nhận API chặn trước khi kết nối ghi dữ liệu.
- AI đang dùng cấu hình OpenAI đã lưu. API tải được 95 mô hình và sinh nội dung thử thành công với mô hình đang chọn; credential không được đưa vào log hoặc phản hồi.

## Cần dịch vụ hoặc credential để test end-to-end

- Chưa có FTP server/credential để gắn ổ thật. Đã kiểm tra các nhánh từ chối giao thức sai, hostname sai và loopback bị chặn.
- Chưa có AI provider key để gọi model list hoặc sinh nội dung thật. Đã kiểm tra cấu hình OpenAI/Google/Anthropic, mã hóa credential, phản hồi che key, chặn URL nội bộ và sanitizer HTML.
- Chưa có OneSignal credential để gửi thật. Đã kiểm tra lưu/đọc cấu hình đã mã hóa; không gửi push ra ngoài.
- SMTP chưa cấu hình; đã kiểm tra phản hồi chung của yêu cầu quên mật khẩu và nhánh token đặt lại không hợp lệ, chưa thể kiểm tra gửi email.
- Zoho, Online Convert và ZIP Editor không nằm trong phần đang bật của connector PHP cũ; driver cloud bị comment và gói ZIP Editor không có trong project. Chúng chưa được coi là chức năng đang dùng cần chuyển.

