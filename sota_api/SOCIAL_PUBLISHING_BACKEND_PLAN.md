# Kế hoạch BE: soạn và đăng bài lên mạng xã hội

Tài liệu này là yêu cầu triển khai cho Antigravity. Phạm vi hiện tại chỉ là **backend FastAPI**. Không sửa giao diện PHP trong giai đoạn này; frontend sẽ tích hợp sau khi API và hợp đồng dữ liệu ổn định.

## 1. Mục tiêu

Xây một backend dùng chung để:

1. Lưu bài nháp gồm nội dung, tiêu đề tùy chọn, ảnh/video và thông tin người tạo.
2. Tạo gợi ý nội dung bằng cấu hình AI đang có; người dùng phải duyệt trước khi đăng.
3. Tạo ảnh thật bằng nhà cung cấp có hỗ trợ sinh ảnh, lưu ảnh vào kho media hiện có và trả URL/metadata an toàn.
4. Chọn một hoặc nhiều tài khoản/kênh đích, xem và lưu nội dung riêng cho từng nền tảng.
5. Đăng ngay hoặc lên lịch. Việc gọi nền tảng phải chạy qua hàng đợi/worker, không giữ request HTTP chờ nền tảng xử lý.
6. Lưu trạng thái từng kênh, mã bài đăng bên ngoài, URL bài đăng, lỗi đã làm sạch và lịch sử thử lại.
7. Sửa hoặc xóa bài qua API chính thức khi tài khoản và ứng dụng được cấp quyền tương ứng.
8. Không nhận, lưu hoặc dùng số điện thoại/mật khẩu Zalo cá nhân để tự đăng bài.

Đăng bài thật còn phụ thuộc tài khoản developer, quyền OAuth, xét duyệt ứng dụng và domain truyền media của từng nền tảng. BE phải trả trạng thái capability rõ ràng, không đánh dấu một thao tác là khả dụng nếu chưa được cấp quyền.

## 2. Phạm vi theo nền tảng

### 2.1 Zalo OA

- Tích hợp bằng Zalo OA OpenAPI và OAuth của Zalo App.
- Kết nối một hoặc nhiều OA; lưu OA ID, tên hiển thị, scopes/quyền được cấp, thời hạn token.
- Tạo bài viết, đọc trạng thái, cập nhật hoặc xóa theo đúng API và quyền bài viết mà OA cấp.
- Trước khi triển khai thao tác xóa/chỉnh sửa, đối chiếu tài liệu endpoint hiện hành và ghi capability cụ thể vào API trạng thái. Nếu API không cho phép thao tác nào đó thì báo `unsupported` và trả hướng dẫn quản lý trong OA Manager.
- Không dùng tài khoản cá nhân của admin làm cách thay thế OA API.

### 2.2 Facebook Page

- Dùng Meta Graph API và Page Access Token lấy qua OAuth; không lưu mật khẩu Facebook.
- Hỗ trợ đăng nội dung/ảnh và tra cứu bài của Page khi được cấp quyền phù hợp.
- Yêu cầu Page task `CREATE_CONTENT`; xin scopes cần thiết cho luồng cụ thể, tối thiểu xem xét `pages_manage_posts`, `pages_read_engagement`, `pages_show_list`.
- Xóa bài qua API phải là capability theo quyền thật của ứng dụng: Meta ghi rõ thao tác API này chỉ dành cho một số developer. Nếu app chưa được phép, không hiển thị kết quả thành công giả; trả lỗi/capability `manual_required` và giữ link bài để người quản trị mở trong Meta Business Suite.
- Gắn Page ID với account connection, không cho client gửi tùy ý Page ID ở mọi request để tránh đăng nhầm Page.

### 2.3 TikTok

- Dùng TikTok Content Posting API. Có hai chế độ: đăng trực tiếp (`video.publish`) và gửi bản nháp để người dùng hoàn tất trong TikTok (`video.upload`).
- Trước khi đăng trực tiếp, truy vấn creator info và kiểm tra privacy settings/options trả về cho creator. Chỉ gửi lựa chọn người dùng đã xác nhận.
- Lưu `publish_id`, hỏi/truy nhận trạng thái đến khi hoàn tất, thất bại hoặc hết thời gian theo giới hạn API.
- Liệt kê video công khai nếu app được cấp `video.list`. Chỉnh sửa/xóa bài chỉ bật khi được cấp `video.manage`; đây là quyền riêng và có thể áp dụng với các bài của tài khoản ngoài những bài do hệ thống này tạo.
- Khi app chưa qua audit, direct post có thể bị giới hạn ở chế độ riêng tư. Trạng thái API phải diễn đạt đúng giới hạn này.
- Ảnh dùng domain hoặc URL prefix HTTPS công khai đã xác minh trong TikTok Developer Portal. Nếu chưa cấu hình được domain đã xác minh, không chạy publish ảnh bằng URL nội bộ hoặc localhost.
- Hỗ trợ media theo giới hạn và loại file của TikTok; không giả định upload xong là bài đã đăng.

### 2.4 Zalo cá nhân

- Không tạo OAuth giả, không tự động đăng nhập trình duyệt và không tạo trường nhận số điện thoại/mật khẩu.
- Backend chỉ tạo bản nội dung/ảnh sẵn sàng chia sẻ, trạng thái `manual_share_required`, kèm URL tài sản có thời hạn hoặc media reference để frontend đưa người dùng sang luồng chia sẻ Zalo chính thức.
- Không ghi nhận “đã đăng” nếu nền tảng không trả xác nhận qua API. Người dùng có thể đánh dấu đã chia sẻ; phải phân biệt đây là xác nhận thủ công.

## 3. Tổ chức code phù hợp repository

Backend hiện nằm trong `sota_api`; ứng dụng chính là `app.py`, dùng FastAPI, PyMySQL/MySQL và `get_current_user` để bảo vệ route quản trị. Tách phần mới thành module để không làm `app.py` phình thêm:

```text
sota_api/
  social_publishing.py       # router, schema, CRUD, OAuth orchestration
  social_security.py         # token encryption, OAuth state, safe error conversion
  social_providers/
    base.py                  # interface + capability model
    zalo_oa.py
    facebook_page.py
    tiktok.py
  social_worker.py           # worker CLI cho job publish/sync/delete
  migrations/
    002_social_publishing.sql
```

Nếu các module provider cần nhiều logic hơn, mỗi provider có thể chia client và mapper riêng. `app.py` chỉ tạo/include router với dependencies hiện hữu. Không sao chép code session/admin auth.

## 4. Schema MySQL đề xuất

Migration phải dùng `DB_PREFIX` hiện hành hoặc nêu rõ bảng mới dùng prefix `table_`; không tự tạo bảng vào schema khác. Kiểm tra charset/collation/timezone đang dùng trước khi viết migration. Migration phải idempotent hoặc có hướng dẫn kiểm tra trước khi chạy; không tự chạy trên production.

### `table_social_accounts`

- `id` BIGINT PK
- `platform` VARCHAR: `zalo_oa`, `facebook_page`, `tiktok`
- `external_account_id` VARCHAR; ID OA/Page/open_id, unique theo platform và account ID
- `display_name` VARCHAR
- `status` VARCHAR: `connected`, `reauthorization_required`, `disconnected`, `error`
- `granted_scopes` JSON/TEXT
- `access_token_ciphertext`, `refresh_token_ciphertext` TEXT nullable
- `access_token_expires_at`, `refresh_token_expires_at` DATETIME nullable
- `token_key_version` SMALLINT
- `capabilities_json` JSON/TEXT: quyền phát hiện được, không chứa secret
- `connected_by_admin_id`, `created_at`, `updated_at`, `last_checked_at`
- `last_error_code` VARCHAR nullable; tuyệt đối không lưu raw token hoặc response chứa secret
- `is_active` TINYINT

Tokens phải mã hóa AEAD trước khi ghi DB. Khóa mã hóa riêng `SOCIAL_TOKEN_ENCRYPTION_KEY` lấy từ secret môi trường/secret manager, không lưu cạnh ciphertext. Không dùng `JWT_SECRET` làm khóa mới nếu có thể tách riêng; có hỗ trợ key version và quy trình rotate. API response không bao giờ trả token, chỉ trả `has_access_token`, `expires_at`, scopes/capabilities và hint không nhạy cảm.

### `table_social_posts`

- `id` BIGINT PK
- `title` VARCHAR nullable
- `body_text` MEDIUMTEXT; nội dung chuẩn đã duyệt
- `media_json` JSON/TEXT: chỉ lưu media ID/path trong kho hiện hành, MIME, dimensions, checksum; không lưu data URI/base64 dài hạn
- `created_by_admin_id`, `updated_by_admin_id`
- `state` VARCHAR: `draft`, `ready`, `scheduled`, `publishing`, `published`, `partial`, `failed`, `cancelled`
- `scheduled_at` DATETIME nullable; chuẩn UTC trong DB, API nhận/trả ISO-8601 có timezone
- `created_at`, `updated_at`, `deleted_at` nullable
- Soft delete bài gốc; chỉ hard-delete media khi chắc chắn không còn được bài/kênh khác tham chiếu

### `table_social_post_targets`

- `id` BIGINT PK, `post_id` FK, `social_account_id` FK
- `platform_payload_json` JSON/TEXT: caption, title, privacy, hashtags và cài đặt đã duyệt cho riêng kênh
- `state` VARCHAR: `draft`, `queued`, `publishing`, `published`, `failed`, `delete_queued`, `deleted`, `manual_share_required`, `unsupported`
- `external_post_id`, `external_url`, `provider_publish_id` nullable
- `published_at`, `last_attempt_at`, `attempt_count`
- `last_error_code`, `last_error_message` đã redact/giới hạn độ dài
- unique constraint phù hợp để một bài không tạo target trùng cùng tài khoản

### `table_social_jobs`

- Một hàng cho mỗi tác vụ publish, poll status, delete hoặc refresh account.
- `id`, `target_id`, `job_type`, `state`, `available_at`, `attempt_count`, `max_attempts`, `lease_until`, `locked_by`, `idempotency_key`, `last_error_code`, `created_at`, `updated_at`.
- Có unique idempotency key để retry/worker restart không tạo bài trùng.
- Chỉ retry lỗi tạm thời (timeout, rate limit theo `Retry-After`, 5xx); lỗi permission/invalid media không tự retry vô hạn.
- Có giới hạn retry, exponential backoff và dead-letter/failed state hiển thị được.

### `table_social_oauth_states`

- Lưu hash của state ngẫu nhiên một lần, admin khởi tạo, platform, thời gian hết hạn và trạng thái đã dùng.
- State hết hạn ngắn (ví dụ 10 phút), one-time, consume atomically; raw state không lưu DB.
- Nếu provider hỗ trợ PKCE thì dùng PKCE.
- Dọn state hết hạn định kỳ.

## 5. Hợp đồng API

Mọi API quản trị dưới đây cần `Depends(get_current_user)` hiện có và áp dụng xác thực/CSRF/origin như route Sota hiện hành. Callback OAuth là route công khai có giới hạn, chỉ tin state một lần đã ký/đối chiếu DB; không nhận account ID để ghi đè tùy ý.

### Kết nối tài khoản

- `GET /api/admin/social/capabilities`
  - Trả danh sách provider, cấu hình callback/media domain hiện có, trạng thái quyền và hành động khả dụng.
  - Không trả client secret hoặc token.
- `GET /api/admin/social/accounts`
  - Trả connected accounts và trạng thái/capability theo từng account.
- `POST /api/admin/social/oauth/{platform}/start`
  - Tạo state one-time; trả `authorization_url`, `expires_at`.
  - Chỉ chấp nhận `zalo_oa`, `facebook_page`, `tiktok`; Zalo cá nhân trả capability manual, không mở OAuth giả.
- `GET /api/social/oauth/{platform}/callback`
  - Đối chiếu state, đổi code ở provider, lấy đúng account/page, lưu encrypted tokens và scopes, rồi redirect về một URL frontend cố định trong allowlist.
  - Không echo `code`, token, provider response hoặc error raw lên URL.
- `DELETE /api/admin/social/accounts/{account_id}`
  - Ngắt kết nối; revoke token qua provider nếu có API, xóa ciphertext cục bộ dù revoke lỗi; lưu audit event đã redact.
- `POST /api/admin/social/accounts/{account_id}/refresh-capabilities`
  - Kiểm tra token/permission và cập nhật scopes/capabilities; không gọi publish thật.

### Bài và nội dung theo kênh

- `POST /api/admin/social/posts` tạo draft.
- `GET /api/admin/social/posts?state=&platform=&from=&to=&limit=&cursor=` danh sách có pagination.
- `GET /api/admin/social/posts/{post_id}` trả bài gốc và từng target.
- `PATCH /api/admin/social/posts/{post_id}` cập nhật draft/scheduled chưa publish; không âm thầm ghi đè bài đã đăng.
- `DELETE /api/admin/social/posts/{post_id}` soft-delete draft và hủy job chưa chạy. Bài đã publish phải đi qua thao tác delete theo từng target.
- `POST /api/admin/social/posts/{post_id}/targets` thêm account đích và payload riêng cho platform.
- `PATCH /api/admin/social/targets/{target_id}` cập nhật payload khi còn ở draft/failed; nếu đã publish, gọi flow edit riêng và kiểm tra permission.
- `POST /api/admin/social/posts/{post_id}/generate-copy`
  - Input: topic, language, tone, optional source/body, danh sách account/platform.
  - Output: gợi ý riêng từng platform, model/provider, warnings/limits; không tự lưu làm nội dung đã duyệt và không tự đăng.
- `POST /api/admin/social/posts/{post_id}/generate-image`
  - Gọi API sinh ảnh thật của provider đã cấu hình, không trả một prompt rồi tuyên bố là ảnh.
  - Validate loại file/size, lưu qua cơ chế media an toàn hiện có; trả media ID và metadata.
  - Nếu provider/model hiện hành không hỗ trợ image generation thì trả `422/503` với code rõ ràng, không giả lập output. Chỉ thêm cấu hình image model riêng nếu provider yêu cầu.

### Publish, lịch và theo dõi

- `POST /api/admin/social/targets/{target_id}/publish`
  - Yêu cầu xác nhận rõ; validate trạng thái account, scopes, media, payload và idempotency key.
  - Tạo job, trả `202 Accepted` với `job_id` và trạng thái `queued`.
- `POST /api/admin/social/posts/{post_id}/schedule`
  - Nhận giờ ISO-8601 có timezone; reject giờ không hợp lệ/quá khứ; tạo job cho từng target.
- `POST /api/admin/social/jobs/{job_id}/cancel` hủy nếu job chưa bắt đầu và provider chưa nhận lệnh.
- `GET /api/admin/social/jobs/{job_id}` trạng thái hiện tại.
- `GET /api/admin/social/publications` lịch sử bài đăng theo account/platform/date/state.
- `POST /api/admin/social/targets/{target_id}/retry` chỉ retry lỗi tạm thời hoặc lỗi đã sửa; bảo đảm idempotency.
- `POST /api/admin/social/targets/{target_id}/delete`
  - Kiểm tra capability `delete`. Trả `202` nếu queue được API delete; `409` với `manual_required` nếu cần thao tác trên web; không xóa record cục bộ làm người dùng tưởng bài ngoài nền tảng đã bị gỡ.
- `POST /api/admin/social/targets/{target_id}/mark-manually-shared` dùng cho Zalo cá nhân; yêu cầu xác nhận thủ công, đặt actor và timestamp; không gán external post ID giả.

### Envelope phản hồi/lỗi

Thống nhất lỗi dạng `{ "code": "permission_missing", "message": "...", "retryable": false, "platform": "..." }`. Không trả stacktrace, token, authorization code, full provider payload, secret hoặc thông tin cá nhân không cần thiết. HTTP status phải nhất quán: 401/403 cho xác thực/quyền admin, 404, 409 cho trạng thái/capability, 422 input, 429 rate limit, 502/503 provider/config, 202 job đã xếp hàng.

## 6. Adapter/provider interface

Tạo interface dùng chung, mỗi provider triển khai khả năng thật:

```python
class SocialProvider(Protocol):
    platform: str
    def authorization_url(self, state: str, redirect_uri: str) -> str: ...
    def exchange_code(self, code: str, redirect_uri: str) -> TokenResult: ...
    def refresh_token(self, account: SocialAccount) -> TokenResult: ...
    def get_account(self, token: SecretStr) -> AccountInfo: ...
    def capabilities(self, account: SocialAccount) -> CapabilitySet: ...
    def publish(self, account: SocialAccount, payload: PublishPayload, key: str) -> PublishResult: ...
    def poll_status(self, account: SocialAccount, provider_id: str) -> PublishResult: ...
    def edit(self, account: SocialAccount, post_id: str, payload: PublishPayload) -> ActionResult: ...
    def delete(self, account: SocialAccount, post_id: str) -> ActionResult: ...
```

Các method có thể trả `unsupported` khi platform không cung cấp/quyền chưa có; không implement giả. Dùng HTTP client có timeout kết nối/đọc, giới hạn response, TLS verification bật, không theo redirect mù quáng khi gửi secret. Redact header/body nhạy cảm khỏi log.

## 7. AI và media

- Tái sử dụng `ai_provider.py` cho sinh text, không nhân đôi logic API key/model.
- Prompt social cần nói rõ nền tảng, đối tượng, mục tiêu, giọng văn, độ dài; output có schema JSON để mỗi platform có caption/title/hashtags và warning. Validate JSON, sanitize trước khi trả.
- Tách “AI gợi ý” khỏi “người duyệt”: API không publish nội dung chỉ vừa được sinh.
- Hiện endpoint `image_prompt` chỉ tạo prompt văn bản. Antigravity phải thêm adapter sinh ảnh thật theo API/model có hỗ trợ; prompt-only không được tính hoàn thành chức năng tạo ảnh.
- Lưu output bằng kho media hiện tại hoặc media service riêng, kiểm tra MIME bằng nội dung file, kích thước, pixel/duration, quét path traversal, random filename, quyền đọc/ghi an toàn.
- URL đưa cho nền tảng phải là HTTPS public URL hợp lệ. Với TikTok PULL_FROM_URL phải là domain/prefix đã verify. URL ký số phải đủ TTL cho nền tảng tải file, giới hạn đúng một object và không mở quyền liệt kê kho media.
- Không để provider tải URL nội bộ, localhost, metadata IP hoặc media chưa được phép; kiểm tra SSRF và ownership của media ID.

## 8. Worker và hẹn giờ

- Không dùng background task trong web process làm hàng đợi duy nhất; restart API không được làm mất job.
- Tạo worker chạy riêng: `python -m social_worker` hoặc lệnh tương đương, lấy job MySQL theo lease/claim atomically, xử lý lần lượt theo rate limit của từng provider/account.
- Nếu triển khai nhiều worker, chỉ một worker claim được một job; dùng transaction/conditional update và lease timeout. Không phụ thuộc `SKIP LOCKED` nếu MySQL ở môi trường chưa xác nhận hỗ trợ.
- Trước mỗi publish, xác minh target vẫn queued, account còn active, token còn hợp lệ, media còn tồn tại và consent/privacy hợp lệ.
- Gửi idempotency key nếu provider hỗ trợ; nếu timeout sau khi provider có thể đã nhận bài, tra trạng thái/reconcile trước khi retry để tránh duplicate.
- Poll TikTok publish status theo nhịp/backoff; tận dụng webhook nếu được cấu hình và chữ ký được xác thực. Không coi HTTP 200 khởi tạo upload là đã đăng.
- Job lỗi vĩnh viễn chuyển failed; timeout/rate limit/5xx dùng backoff. Lưu provider request ID an toàn nếu hữu ích.
- Lịch hẹn lưu UTC, giữ timezone nguồn để hiển thị/chẩn đoán DST; cho phép cancel trước khi worker claim.

## 9. Bảo mật bắt buộc

1. Tất cả CRUD/admin/publish APIs dùng admin auth hiện hành. Kiểm tra ownership/role lần nữa ngay trước thao tác provider.
2. OAuth state one-time, ngắn hạn, gắn admin/platform; exact redirect URI allowlist; PKCE khi hỗ trợ; chống login-CSRF/account substitution.
3. Provider client secret nằm trong secret manager/env production, không trong request, DB plaintext hoặc frontend. Cấu hình callback URI cố định.
4. Token được encrypt-at-rest bằng AEAD, key tách riêng, rotation có version, access token không xuất hiện trong JSON/log/error/traceback.
5. Không nhận password mạng xã hội. Không log request authorization headers, full callback query hoặc raw provider errors.
6. Kiểm tra SSRF đối với media URL/AI base URL; HTTPS, host allowlist/capability, redirect policy, timeout và response-size limit.
7. Giới hạn request và file theo cấu hình; kiểm tra extension + MIME + file signature; chống file giả, quá dung lượng, archive bomb nếu có hỗ trợ archive.
8. Audit event cho connect/disconnect, create/edit/schedule/publish/retry/delete/manual-share; ghi admin ID, object ID, timestamp, action/result code, không ghi secret hoặc nội dung riêng tư không cần thiết.
9. Rate limit theo admin/account/platform; respect quota và `Retry-After`; không retry lỗi permission/validation.
10. Callback trả lỗi đã làm sạch; không đưa authorization code/token vào redirect URL cuối.

## 10. Thứ tự Antigravity nên triển khai

### Giai đoạn A — Contract và lưu trữ (chưa cần credential nền tảng)

- Đọc `app.py`, `ai_provider.py`, media routes, auth middleware, `requirements.txt`, schema MySQL thật và các migration hiện có.
- Chốt DTO/error format/enum/capability; tạo migration cho OAuth state, account, post, target, job.
- Viết CRUD draft/target, pagination, soft-delete, lịch sử audit.
- Tạo provider interface và fake/mock provider chỉ cho test; mock không được bật trong production.
- Tiêu chí hoàn tất: draft CRUD hoạt động, state transitions hợp lệ, không lộ token, migration rollback/backup được hướng dẫn.

### Giai đoạn B — Worker và AI

- Tạo hàng đợi MySQL/worker, claim lease, retry/backoff, idempotency, cancel và job status.
- Tích hợp text generation qua AI config hiện có theo platform; trả warnings.
- Thêm actual image generation adapter/provider capability, lưu media an toàn. Nếu chưa có image-capable key/model, API trả cấu hình thiếu rõ ràng.
- Tiêu chí hoàn tất: mô phỏng worker restart không mất job/không tạo duplicate; AI text không auto-publish; file sinh ảnh có media ID và kiểm tra được.

### Giai đoạn C — OAuth và Zalo OA

- Tạo cấu hình provider từ env/secret manager; OAuth start/callback/state; token encryption/refresh/revoke.
- Implement OA article API theo nhóm quyền thật; đồng bộ/poll trạng thái; capability cho create/edit/delete.
- Tiêu chí hoàn tất: OAuth account thật nếu có app test; nếu thiếu credential thì endpoint báo cấu hình thiếu, còn fake provider chỉ chạy trong test; không tuyên bố live publish thành công.

### Giai đoạn D — Facebook Page

- OAuth, chọn Page mà admin được quản lý, đổi/lưu Page token an toàn, validate Page task và scopes.
- Implement text/photo publish, read/update nếu quyền cho phép; delete chỉ bật sau khi app được Meta cấp khả năng.
- Tiêu chí hoàn tất: có account test và bài test thật; nếu delete quyền thiếu, assert API trả `manual_required`, không ghi deleted.

### Giai đoạn E — TikTok

- OAuth Login Kit + Content Posting API, direct post và upload draft, creator-info/privacy, upload media, publish status polling/webhook.
- `video.list` và `video.manage` là capabilities độc lập. Chỉ expose edit/delete nếu scope thực tế cho phép.
- Validate domain media đã verify và audit/app review state.
- Tiêu chí hoàn tất: test private/draft flow bằng creator test; public direct post chỉ ghi nhận khi audit/permissions thực sự cho phép.

### Giai đoạn F — Zalo cá nhân và hoàn thiện vận hành

- Chỉ API tạo package/manual share, signed media URL, mark-manual status; tuyệt đối không làm password login.
- Bổ sung runbook cấu hình OAuth callback, domain verification, worker service, key rotation, backup DB, revoke/disconnect, xử lý job stuck.
- Bàn giao API docs/Swagger schema (trong môi trường non-production), migration, sample env không có secret và ma trận capabilities.

## 11. Danh sách cấu hình cần chuẩn bị (không yêu cầu mật khẩu tài khoản)

- Chung: public HTTPS API base URL, callback URLs, media public base URL đã phục vụ file an toàn, worker process, `SOCIAL_TOKEN_ENCRYPTION_KEY` ngẫu nhiên 32 byte hoặc theo format key service.
- Zalo OA: Zalo Developer App ID/secret ở secret manager, OA authorize ứng dụng, callback allowlist, quyền bài viết.
- Facebook: Meta App ID/secret, redirect URI, Page admin test account, review/scopes/task cần thiết, xác nhận app có được phép delete API hay không.
- TikTok: Developer App credentials, Content Posting API product, Login Kit, scope `video.publish`/`video.upload` và khi cần `video.manage`/`video.list`, verified media domain/prefix, audit status.
- AI: provider/model hỗ trợ text; provider/model có image generation và API key tương ứng nếu muốn tạo ảnh thật.
- Không có credential OA/Page/TikTok thì vẫn làm được schema, CRUD, OAuth framework, worker và mock-level checks; **không thể xác nhận publish live**.

## 12. Tiêu chí nghiệm thu backend

- [ ] Migration không ghi đè schema/data cũ, có backup/rollback hướng dẫn.
- [ ] CRUD draft, platform payload và pagination hoạt động; malformed/oversized payload bị từ chối.
- [ ] OAuth state hết hạn/đã dùng/sai platform bị từ chối; callback không tiết lộ code/token.
- [ ] Tokens mã hóa trong DB; response/log không có token; disconnect xóa local token và revoke nếu provider hỗ trợ.
- [ ] Không thể publish nếu thiếu account, scope, media, content hoặc consent/privacy settings cần thiết.
- [ ] Publish trả job `202`; worker cập nhật đúng state; retry không duplicate; worker restart không làm mất job.
- [ ] Partial failure của nhiều target được báo theo từng target, không gộp thành “thành công hết”.
- [ ] Edit/delete chỉ chạy với capability đã được kiểm chứng; nếu không, trả `unsupported`/`manual_required`.
- [ ] AI sinh text/image chỉ tạo draft/gợi ý; không tự đăng; ảnh là file thực, không phải prompt text.
- [ ] Zalo cá nhân không có trường password và không giả lập trạng thái đăng tự động.
- [ ] README ghi cách cấu hình local, chạy migration/worker, callback URL, production secrets, queue recovery và giới hạn quyền từng nền tảng.
- [ ] Có test unit cho state transitions, OAuth state, encryption, idempotency, permissions, retry/backoff và provider errors; có integration tests với mock HTTP. Live tests chỉ chạy khi có tài khoản test và người quản trị duyệt từng bài thử.

## 13. Điều không được coi là hoàn tất

- Có endpoint trả `success` nhưng chưa gọi API thật.
- Có nội dung AI/prompt nhưng không có file ảnh khi yêu cầu sinh ảnh.
- Lưu link bài trong DB nhưng không đối chiếu trạng thái nền tảng.
- Nói “xóa bài thành công” khi mới xóa record trong DB.
- Đăng TikTok công khai khi app mới chỉ cho private/draft.
- Đưa secret/token vào PHP, JS, response, commit, log hoặc bảng plaintext.
- Tự đăng Zalo cá nhân bằng password/browser automation.

## 14. Tài liệu chính thức để Antigravity đối chiếu khi code

- [Zalo Platform: OA OpenAPI](https://docs.zaloplatforms.com/docs/OA)
- [Zalo Developers: Social Share](https://developers.zalo.me/docs/social/share)
- [Meta Graph API: Page Feed](https://developers.facebook.com/docs/graph-api/reference/page/feed/)
- [Meta Graph API: Page Post và giới hạn xóa qua API](https://developers.facebook.com/docs/graph-api/reference/page-post/)
- [TikTok Content Posting API Overview](https://developers.tiktok.com/docs/en/content-posting-api-overview)
- [TikTok API Scopes](https://developers.tiktok.com/docs/en/tiktok-api-scopes)
- [TikTok Content Posting Media Requirements](https://developers.tiktok.com/docs/en/content-posting-api-media-requirements)

Trước khi chốt adapter, Antigravity cần kiểm tra phiên bản tài liệu và quyền ứng dụng thực tế ở Developer Portal; không suy ra quyền từ việc endpoint tồn tại trong tài liệu.
