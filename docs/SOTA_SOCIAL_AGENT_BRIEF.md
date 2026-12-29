# Sota Social Studio – Yêu cầu triển khai và kiểm thử hồi quy

## 1. Lệnh điều phối cho agent chính

Hãy đóng vai PO và **tạo đúng 2 sub-agent độc lập** trước khi triển khai. Gửi toàn bộ tài liệu này cho cả hai. PO điều phối và quyết định nghiệm thu dựa trên bằng chứng.

| Agent | Trách nhiệm | Đầu ra |
|---|---|---|
| 1 – Developer | Khảo sát mã hiện tại, lập bản đồ ảnh hưởng, triển khai FE, BE, worker, lưu trữ và migration khi cần. Viết kiểm thử tự động, sửa lỗi do Reviewer báo. | Danh sách thay đổi, cách chạy, kết quả test, hướng dẫn triển khai và khôi phục |
| 2 – Reviewer | Độc lập đọc mã, kiểm tra từng trang, từng chức năng, dữ liệu trước và sau, tương tác giữa các module và ảnh hưởng tới chức năng cũ. Tự chạy lại kiểm thử và tìm trường hợp Developer bỏ sót. | Báo cáo lỗi có cách tái hiện, bằng chứng, kết quả kiểm tra lại và kết luận từng hạng mục |

Reviewer không tự sửa mã nghiệp vụ để tránh tự nghiệm thu thay đổi của mình. Reviewer có thể viết test độc lập. Developer chịu trách nhiệm sửa lỗi. Nếu môi trường không hỗ trợ tạo sub-agent, báo rõ giới hạn cho PO, không tuyên bố đã có đánh giá độc lập.

### Quy trình bắt buộc

1. Trước khi sửa, Reviewer chạy các luồng cũ trên dữ liệu thử, ghi nhận lỗi có sẵn, ảnh chụp, trạng thái DB, số job và phiên bản mã. Developer xác định các nơi dùng chung dữ liệu, API, bộ xử lý media và worker.
2. Developer triển khai lần lượt tóm tắt, sắp xếp ảnh, đồng bộ ngược và video. Với từng trang đã sửa, bàn giao ngay cho Reviewer khi có thể chạy thử. Không dồn toàn bộ review đến cuối dự án.
3. Reviewer kiểm tra từng chức năng trên từng trang liên quan, cả luồng thành công, thất bại, thao tác đồng thời và hành vi cũ. Ghi kết quả theo mục 6.
4. Nếu có lỗi, Reviewer gửi Developer các bước tái hiện và bằng chứng. Developer sửa, bổ sung test chống tái phát và trả lại đúng phiên bản đã sửa. Reviewer chạy lại ca lỗi và các ca liên quan. Lặp đến khi đạt hoặc có trở ngại cụ thể.
5. Sau khi tích hợp cả bốn nhóm, Reviewer chạy lại toàn bộ mục 4 và 5 trên cùng phiên bản cuối. Nếu sửa thêm, kiểm tra lại vùng ảnh hưởng và chạy lại bộ hồi quy trước khi kết luận.
6. PO đối chiếu bằng chứng, phân biệt lỗi cũ, lỗi mới và phần chưa xác minh. Không đánh dấu đạt chỉ vì build thành công hay Developer báo đã sửa.

## 2. Phạm vi và nguyên tắc

- Phạm vi chính gồm Zalo cá nhân qua QR, Zalo OA và Facebook Fanpage. Kiểm tra cả Đăng bài chung, trình soạn riêng, Quản lý bài đã đăng, màn hình sửa bài và trang chia sẻ QR trên điện thoại.
- Giữ giao diện và hành vi cũ ngoài các thay đổi được nêu. TikTok, thư viện media, tin tức, Case Study và website Public chỉ cần kiểm tra hồi quy nếu dùng chung thành phần hoặc dữ liệu. Không tự mở rộng chức năng cho các module này.
- Bắt đầu từ các file dưới đây, xác minh lại luồng thực tế của phiên bản đang làm việc. Không sửa trực tiếp bundle đã build.

| Khu vực | Điểm bắt đầu |
|---|---|
| React | sota_admin/src/pages/SocialStudioPage.tsx, SocialMultiAndConfigViews.tsx, SocialPublicationsManagerView.tsx |
| FastAPI | sota_api/app.py, social_publishing.py, social_share_page.py |
| Nền tảng và worker | sota_api/social_providers/, social_worker.py, social_media_storage.py, social_config_store.py |
| Dữ liệu | sota_api/migrations/, bảng social_posts, social_post_targets, social_jobs, social_share_packages và social_audit_logs theo prefix đang cấu hình |

Dùng DB clone, kho media thử và tài khoản thử. Cô lập worker thử khỏi hàng đợi thật. Không xuất bản công khai, gửi thông báo, xóa bài thật hoặc làm lộ media riêng tư. Chỉ thử trên dịch vụ thật khi được phép và có cách bảo đảm trạng thái ẩn. Nếu chưa thể thử, dùng mô phỏng và ghi rõ giới hạn. Không ghi token, cookie, mật khẩu, URL ký đầy đủ vào log hay bằng chứng.

Tra tài liệu API chính thức hiện hành cho từng loại bài, quyền ứng dụng và phiên bản API. Ghi nguồn, ngày kiểm tra, giới hạn và khả năng thực tế của tài khoản. Không hứa hỗ trợ trường mà nền tảng không cung cấp.

## 3. Bốn nhóm chức năng

### F1. Kéo thả để thêm và sắp xếp ảnh

- Cho phép thả một hoặc nhiều ảnh từ máy tính vào vùng đính kèm, giữ nút chọn file cũ. Phân biệt thả file mới với di chuyển ảnh đã có.
- Hiển thị vị trí thả, ảnh đang di chuyển, số thứ tự và lỗi riêng từng file. Có cách đổi vị trí trên màn hình cảm ứng và bằng bàn phím.
- Cho phép xóa, thay thế, kéo đổi vị trí mà vẫn giữ đúng quan hệ ảnh với chú thích. Duy trì thứ tự người dùng chọn kể cả khi các lượt upload hoàn thành lệch nhau. Đổi vị trí không tải lại file.
- Với bài ảnh Zalo OA, ảnh đầu là ảnh bìa và có nhãn rõ ràng. Khi đổi hoặc xóa ảnh đầu, cập nhật cả ảnh bìa trong dữ liệu gửi và phần thân bài. Không để URL bìa cũ ghi đè lựa chọn mới.
- Với Facebook, gửi ảnh theo thứ tự đã lưu. Kiểm tra riêng thứ tự gửi và bố cục nền tảng thực tế hiển thị. Với QR, giữ thứ tự trên trang chia sẻ.
- Kiểm tra thứ tự sau lưu nháp, tải lại, chỉnh sửa, nhân bản, hẹn giờ, worker xử lý và thử lại. Nếu API không cho sửa media bài đã đăng, giải thích giới hạn trước khi lưu. Không báo đã cập nhật từ xa khi chỉ đổi local.

**Nghiệm thu F1.** Thêm A, B, C, D rồi sắp thành D, C, A, B. Lưu và mở lại. Kiểm tra giao diện, DB, dữ liệu gửi và ảnh bìa D. Xóa D thì C thành bìa. Thay A tại chỗ, kiểm tra không mất chú thích của B, không trùng ảnh và không ảnh hưởng bản gốc khi đang sửa bản sao.

### F2. Đăng bài kèm video

| Kênh | Kết quả cần có |
|---|---|
| Zalo cá nhân | Hoàn thiện QR, xem trước, tải và chia sẻ video trên điện thoại. Người dùng tự hoàn tất đăng. Không tự đánh dấu đã đăng khi chỉ tạo hoặc quét QR. |
| Zalo OA | Tích hợp quy trình video chính thức gồm tải video, kiểm tra xử lý, lấy mã video, gắn ảnh đại diện và tạo đúng loại nội dung theo quyền API. |
| Facebook Fanpage | Đăng video thường kèm nội dung qua API chính thức. Reels ngoài phạm vi. |
| Đăng bài chung | Kiểm tra từng kênh trước khi gửi, hiển thị kênh nào hỗ trợ và lý do chặn. Không tự bỏ video hoặc tự gửi một phần lựa chọn khi chưa được người dùng đồng ý. |

- Chọn hoặc kéo thả video, xem trước, hiển thị tên, dung lượng, thời lượng, độ phân giải. Cho chọn ảnh bìa khi được hỗ trợ. Có tiến trình upload, hủy, thay thế và thử lại.
- Kiểm tra định dạng thật, codec, dung lượng, thời lượng, tỷ lệ và khả năng kết hợp ảnh với video ở cả FE và BE. Nêu giới hạn theo từng kênh, kiểm tra cả giới hạn proxy và server. Không chỉ tăng giới hạn 25 MiB hiện tại rồi nạp toàn bộ video vào RAM.
- Dùng luồng đọc theo phần, file tạm hoặc multipart phù hợp. Giới hạn số tác vụ đồng thời, dọn file tạm khi hủy hoặc lỗi. Tách xử lý dài khỏi luồng phục vụ API.
- Hỗ trợ lưu nháp, mở lại, hẹn giờ khi kênh cho phép. Phân biệt đã tải lên, nền tảng đang xử lý, thành công đã xác minh, thất bại và chưa rõ kết quả. Không tự đăng lại khi mất phản hồi sau khi gửi.
- Tách kết quả theo kênh. Khi một kênh lỗi, giữ nguyên kết quả kênh đã thành công. Chỉ thử lại kênh lỗi sau khi đối soát.

**Nghiệm thu F2.** Kiểm tra video hợp lệ, file sai định dạng, vượt giới hạn, mất mạng giữa chừng, hủy rồi chọn lại, token hết hạn, nền tảng xử lý chậm và hai worker cùng nhận lại job. Ghi nhận số lần thực sự gửi và mã kết quả theo kênh. Xác nhận luồng đăng ảnh cũ vẫn hoạt động.

### F3. Đồng bộ ngược nội dung thật về Sota

Khi nhấn **Đồng bộ** trên một bài, lấy dữ liệu mới nhất từ đúng tài khoản và mã bài ngoài nền tảng. Nội dung từ xa là nguồn chính trong lần đồng bộ. Không gửi lệnh sửa, đăng lại, chuyển công khai hoặc xóa bài trên nền tảng. Đồng bộ hàng loạt theo tài khoản là đề xuất mở rộng sau khi luồng từng bài đạt.

| Tình huống | Hành vi bắt buộc |
|---|---|
| Đổi tiêu đề, nội dung, tóm tắt, ảnh bìa, ảnh thân bài, chú thích, thứ tự, video, URL hoặc trạng thái ẩn/hiện | Cập nhật đúng dữ liệu riêng của kênh theo các trường API trả về. Hiển thị lần đồng bộ gần nhất và tóm tắt thay đổi. |
| Trường được xác nhận đã xóa hoặc để trống | Xóa giá trị tương ứng ở Sota, không tự sinh lại. |
| API thiếu trường, trả dữ liệu một phần hoặc URL media hết hạn | Giữ giá trị chưa xác định, nêu rõ phần chưa đồng bộ. Không coi thiếu trường là xóa. |
| Xác nhận bài đã bị xóa từ xa | Xóa mềm bản ghi kênh, loại khỏi danh sách hoạt động, giữ lịch sử và ngăn job cũ tự tạo lại bài. |
| Timeout, lỗi quyền, token hết hạn, giới hạn tần suất, lỗi máy chủ hoặc mã không tìm thấy chưa rõ nguyên nhân | Không xóa bài, không ghi đè bằng dữ liệu rỗng. Hiển thị lý do và cho thử lại. |
| Có chỉnh sửa chưa lưu, job đang gửi hoặc hai lần đồng bộ về lệch thứ tự | Cảnh báo hoặc ngăn ghi đè, không cho kết quả cũ ghi đè phiên bản mới. |

- Tách dữ liệu bài gốc và dữ liệu từng kênh. Không sửa hàng loạt các kênh dùng chung một bài. Không xóa vật lý file còn được tham chiếu. Khi mọi kênh đã bị xóa, giữ lịch sử và bản nháp độc lập nếu có.
- Đồng bộ hai lần cùng dữ liệu không tạo bài, job hoặc media trùng. Lưu nhật ký người thao tác, thời điểm, kênh, kết quả và các trường thay đổi.
- Zalo cá nhân qua QR chỉ hiển thị trạng thái có thể xác minh. Nếu không có API đọc bài, ghi rõ giới hạn và không giả lập đồng bộ thành công.

**Nghiệm thu F3.** Tạo bài A dùng chung OA và Facebook. Sửa nội dung OA thành B, thay ảnh, xóa tóm tắt, chuyển ẩn rồi đồng bộ. OA phải hiện B và đúng ảnh, Facebook vẫn là A. Xóa bài OA trên môi trường thử rồi đồng bộ lại. Chỉ OA bị xóa mềm. Lặp với lỗi 403, 429, 5xx và timeout để chứng minh không xóa nhầm.

### F4. Không tự lấy nội dung làm tóm tắt

- Tóm tắt mặc định trống. Khi người dùng không nhập hoặc chủ động xóa, giữ trống qua mọi bước, kể cả lưu nháp, mở lại, nhân bản, chỉnh sửa, hẹn giờ, worker, retry, đồng bộ và xem trước.
- Chỉ trích nội dung khi người dùng nhấn **Tự trích từ nội dung**. Không tự tạo bằng AI. Sau khi người dùng sửa hoặc xóa, không tự điền lại khi nội dung chính thay đổi.
- Rà cả trình soạn riêng, đăng chung, sửa bài, hàm dựng dữ liệu gửi của provider và nơi hiển thị tóm tắt. Không làm mất tóm tắt đã lưu của bài cũ.
- Nếu kênh yêu cầu tóm tắt, cho phép lưu nháp trống và yêu cầu bổ sung trước khi đưa vào hàng đợi hoặc hẹn giờ. Nếu kênh cho phép bỏ trống, gửi đúng quy ước API.

**Nghiệm thu F4.** Thử lần lượt bỏ trống, nhập tay, tự trích, sửa nội dung chính, xóa tóm tắt, lưu và mở lại. So sánh giá trị trên UI, DB và dữ liệu cuối gửi cho từng kênh. Không sử dụng nội dung chính làm giá trị thay thế ngầm.

## 4. Ma trận kiểm tra hồi quy bắt buộc

Reviewer tạo một dòng kết quả riêng cho từng tổ hợp trang, kênh và chức năng áp dụng. Ghi lý do nếu không áp dụng.

| Trang hoặc module | Kiểm tra chức năng cũ sau khi nâng cấp |
|---|---|
| Đăng bài chung | Chọn và bỏ kênh, đổi tài khoản, đăng văn bản hoặc ảnh, lưu nháp, nhân bản, hẹn giờ, kết quả từng kênh |
| Zalo OA | Bài ảnh cũ, bìa và ảnh thân bài, ẩn/hiện, sửa, xác minh trạng thái, cấu hình tài khoản |
| Facebook Fanpage | Văn bản, liên kết, ảnh đơn, album, chỉnh sửa theo quyền, không đổi nhầm Page |
| Zalo cá nhân | QR ảnh cũ, tải và chia sẻ, QR hết hạn hoặc thu hồi, đánh dấu thủ công, kiểm tra trên điện thoại |
| Quản lý bài đã đăng | Tìm kiếm, lọc, phân trang, nhóm theo bài hoặc kênh, số lượng, sửa, đồng bộ, xóa và thử lại |
| Kho media và R2 | Ảnh local cũ, R2 bật/tắt, lỗi upload, đúng MIME và nội dung file, không mất file dùng chung, không có URL lỗi hoặc lộ file riêng tư |
| Worker và DB | Hẹn giờ, hủy, retry, khởi động lại, token hết hạn, khóa, rollback, trạng thái job và kênh nhất quán |
| Cấu hình và phân quyền | Không lộ khóa, không làm mất cấu hình cũ khi lưu, không cho truy cập chéo tài khoản |
| TikTok, tin tức, Case Study, Public | Kiểm tra nhanh luồng dùng chung bị ảnh hưởng. Xác nhận ảnh tin tức vẫn dùng upload/news/ và hiển thị bình thường nếu thay logic upload chung. |

## 5. Kịch bản kết hợp ưu tiên cao

1. Kéo thả nhiều ảnh khi upload chưa xong, đổi bìa, xóa một ảnh đang tải rồi lưu nháp. Kết quả upload đến muộn không được khôi phục ảnh đã xóa.
2. Đổi thứ tự ảnh, xóa tóm tắt, hẹn giờ rồi mở lại. Worker phải lấy đúng phiên bản hợp lệ, không tự điền tóm tắt.
3. Đổi từ bài ảnh sang video rồi quay lại. Không gửi lẫn mã video, bìa hoặc ảnh của chế độ trước.
4. Đăng chung nhiều kênh, một kênh bị lỗi giữa chừng. Thử lại kênh lỗi và chứng minh không gửi lại kênh đã thành công.
5. Một người sửa local trong khi người khác đồng bộ thay đổi từ xa. Không được âm thầm mất nội dung.
6. Đồng bộ phát hiện bài đã xóa trong lúc còn job sửa hoặc retry. Job cũ không được đăng lại bài hay ảnh hưởng kênh khác.
7. Hai worker xử lý video lâu hơn thời gian giữ job, token hết hạn và API phản hồi chậm. Kiểm tra quyền sở hữu job, số lần refresh, số bài tạo và khả năng phục hồi.
8. Upload nhiều video trong lúc đọc Dashboard, sửa tin tức và tải thumbnail. So sánh độ trễ P95, RAM, CPU, kết nối DB và lỗi với mốc trước sửa trên cùng môi trường. Không thử tải trên production.
9. Mô phỏng R2 ghi thành công nhưng URL đọc trả 404, HTML hoặc sai MIME. Không báo media sẵn sàng. Phân biệt lỗi lưu trữ với lỗi nền tảng từ chối.
10. Mở bài và job cũ sau migration. Kiểm tra thứ tự, tóm tắt, liên kết tài khoản, ảnh và mã bài ngoài nền tảng. Thử khôi phục trên bản sao trước khi đề xuất triển khai.

## 6. Bằng chứng và điều kiện nghiệm thu

Reviewer lưu báo cáo trong thư mục riêng theo phiên bản kiểm thử. Mỗi ca phải có bằng chứng đủ để Developer tự tái hiện. Dùng mẫu sau.

| Trường | Nội dung cần ghi |
|---|---|
| Mã ca, phiên bản, môi trường | Trang, kênh, phiên bản mã, dữ liệu thử, mô phỏng hay API thật |
| Điều kiện và thao tác | Trạng thái ban đầu, từng bước, thứ tự thao tác đồng thời nếu có |
| Mong đợi và thực tế | Mô tả cụ thể sai lệch, ảnh hưởng người dùng và chức năng cũ |
| Bằng chứng | Ảnh màn hình hoặc video thao tác, kết quả test, phản hồi API đã che bí mật, dữ liệu DB trước/sau, mã job khi phù hợp |
| Phân loại | Lỗi cũ, lỗi mới hoặc hồi quy. Mức độ nghiêm trọng và phạm vi ảnh hưởng |
| Sửa và kiểm tra lại | Nguyên nhân đã xác minh, phiên bản sửa, kết quả chạy lại ca lỗi và ca liên quan |
| Kết luận | Đạt, Không đạt, Bị chặn hoặc Chưa kiểm tra |

**Chặn phát hành** nếu còn lỗi mất dữ liệu, xóa nhầm, đăng trùng, đăng sai kênh, lộ khóa, chuyển bài ẩn thành công khai hoặc làm hỏng luồng cũ quan trọng. Không coi kết quả mô phỏng là bằng chứng nền tảng thật đã nhận bài. Mọi phần thiếu quyền, thiết bị hoặc tài khoản thử phải ghi rõ là chưa xác minh.

PO nhận bàn giao cuối gồm bảng kết quả F1–F4 theo kênh, danh sách lỗi và bằng chứng kiểm tra lại, báo cáo hồi quy cuối, kết quả build/test, thay đổi DB, hướng dẫn rollback và các giới hạn còn tồn tại. Chỉ kết luận hoàn thành khi đủ bằng chứng cho phạm vi đã nghiệm thu.
