# 1Stream — Facebook Multi-Page Livestream MVP

## 1. Mục tiêu

Cho phép một workspace 1Stream:

1. Kết nối nhiều Facebook Page từ một hoặc nhiều lần đăng nhập Facebook.
2. Lưu mỗi Page như một **kênh phát độc lập**.
3. Chọn ít nhất 2 Page.
4. Tạo một Facebook Live Video trên từng Page.
5. Phát cùng một nguồn video đến tất cả Page đã chọn.
6. Theo dõi trạng thái từng đầu ra và dừng toàn bộ phiên phát.

> Phạm vi MVP dùng Facebook Page. Không thiết kế phát trực tiếp lên hồ sơ cá nhân.

## 2. Phạm vi chức năng

### 2.1 Kết nối Facebook

**Tác nhân:** Quản trị viên workspace.

**Luồng chính:**

1. Người dùng chọn `Kết nối Facebook`.
2. Frontend gọi `GET /api/v1/facebook/oauth/start`.
3. Gateway trả về URL đăng nhập Facebook.
4. Người dùng cấp quyền.
5. Facebook chuyển về callback của gateway.
6. Gateway đổi authorization code thành user access token.
7. Gateway lấy danh sách Page mà người dùng có quyền quản lý.
8. Gateway lưu từng Page và Page access token đã mã hóa.
9. Người dùng quay lại màn hình quản lý kênh.

**Quy tắc:**

- Không trả Page access token về trình duyệt.
- Một Page chỉ tồn tại một lần trong cùng workspace.
- Kết nối lại cùng Page sẽ cập nhật token và metadata.
- Có thể thực hiện OAuth nhiều lần bằng các Facebook login khác nhau.
- Chỉ Page đủ quyền tạo live mới được đánh dấu `ready`.

### 2.2 Quản lý kênh

Mỗi kênh gồm:

- `channel_id`: ID nội bộ.
- `workspace_id`.
- `facebook_page_id`.
- `page_name`.
- `page_picture_url`.
- `status`: `ready`, `permission_error`, `token_expired`, `disconnected`.
- `connected_at`, `updated_at`.
- Page access token được mã hóa ở backend.

Người dùng có thể:

- Xem danh sách Page.
- Kiểm tra trạng thái.
- Kết nối thêm Facebook.
- Ngắt một Page.
- Chọn Page cho phiên live.

### 2.3 Tạo phiên Facebook Multistream

**Điều kiện trước:**

- Có ít nhất 2 Page trạng thái `ready`.
- Nguồn video truy cập được từ máy chạy FFmpeg.
- Tiêu đề không rỗng.

**Request:**

```json
{
  "workspace_id": "demo",
  "channel_ids": ["channel-a", "channel-b"],
  "source_url": "https://example.com/output.mp4",
  "title": "1Stream demo",
  "description": "Phát đồng thời trên hai Facebook Page"
}
```

**Xử lý:**

1. Validate tối thiểu 2 `channel_ids` khác nhau.
2. Kiểm tra Page thuộc workspace và trạng thái `ready`.
3. Gọi Graph API tạo một Live Video cho từng Page.
4. Lấy `stream_url` cho từng Live Video.
5. Chạy một tiến trình FFmpeg với nhiều output.
6. Lưu trạng thái phiên và từng destination.
7. Trả về session ID.

**Nguyên tắc lỗi:**

- Nếu chưa tạo được đủ 2 destination: không chạy FFmpeg.
- Nếu một Page lỗi trong lúc tạo: đánh dấu destination lỗi và rollback các Live Video đã tạo khi có thể.
- Khi FFmpeg kết thúc bất thường: session chuyển `failed`.
- Khi người dùng dừng: terminate FFmpeg, kết thúc từng Facebook Live Video, session chuyển `stopped`.

## 3. Trạng thái

### Session

- `preparing`
- `streaming`
- `partial_failure`
- `failed`
- `stopping`
- `stopped`

### Destination

- `creating`
- `ready`
- `streaming`
- `failed`
- `stopped`

## 4. API MVP

| Method | Endpoint | Mục đích |
|---|---|---|
| GET | `/health` | Health check |
| GET | `/api/v1/facebook/oauth/start` | Tạo URL OAuth |
| GET | `/api/v1/facebook/oauth/callback` | Nhận callback |
| GET | `/api/v1/facebook/channels` | Danh sách Page |
| DELETE | `/api/v1/facebook/channels/{channel_id}` | Ngắt Page |
| POST | `/api/v1/facebook/live-sessions` | Tạo phiên phát ≥2 Page |
| GET | `/api/v1/facebook/live-sessions/{session_id}` | Xem trạng thái |
| POST | `/api/v1/facebook/live-sessions/{session_id}/stop` | Dừng phiên |

## 5. Kiến trúc

```text
React Web
   |
   | HTTPS
   v
Facebook Gateway (FastAPI)
   |-- OAuth + Graph API client
   |-- SQLite channel/session store
   |-- Token encryption
   |-- FFmpeg process manager
   |
   +---- Meta Graph API
   |
   +---- FFmpeg ----> Page A RTMPS
                \---> Page B RTMPS
                \---> Page N RTMPS
```

AI service tạo video như hiện tại. Facebook gateway chỉ chịu trách nhiệm:

- xác thực Facebook;
- quản lý Page/token;
- tạo Live Video;
- phân phối nguồn video;
- quản lý lifecycle phiên live.

## 6. Bảo mật

- `FACEBOOK_APP_SECRET`, khóa mã hóa token và access token chỉ nằm ở backend.
- OAuth callback phải dùng HTTPS ở môi trường thật.
- `state` được ký HMAC và có hạn sử dụng.
- Page token được mã hóa trước khi ghi SQLite.
- Không log token hoặc `stream_url`.
- CORS chỉ cho phép domain frontend đã cấu hình.
- Production cần xác thực người dùng/workspace thay cho header hoặc query demo.
- Production nên dùng PostgreSQL, secret manager và worker/process supervisor.

## 7. Cấu hình Meta App

1. Tạo Meta App phù hợp với Facebook Login.
2. Khai báo OAuth redirect URI:
   `https://<gateway-domain>/api/v1/facebook/oauth/callback`
3. Cấu hình domain frontend và chính sách quyền riêng tư.
4. Yêu cầu các quyền Page/Live cần thiết theo phiên bản Graph API đang dùng.
5. Đưa app qua App Review trước khi dùng với tài khoản ngoài nhóm phát triển.
6. Kiểm tra từng Page thực tế có quyền tạo Live Video.

Tên quyền và endpoint có thể thay đổi theo phiên bản Graph API. Luôn xác nhận lại trong tài liệu Meta trước khi production.

## 8. Acceptance Criteria

### AC-01 — Kết nối nhiều Page

- Khi OAuth trả về từ hai Facebook login khác nhau, hệ thống lưu được Page của cả hai.
- Danh sách kênh không ghi đè Page trước đó.
- Không lộ token trên frontend.

### AC-02 — Chọn tối thiểu 2 Page

- Nút bắt đầu bị khóa khi chọn dưới 2 Page.
- Hai Page trùng ID không được tính là hai kênh.

### AC-03 — Tạo live

- Mỗi Page được tạo một `live_video_id`.
- Session chỉ chuyển `streaming` khi có ít nhất 2 destination sẵn sàng và FFmpeg đã khởi chạy.

### AC-04 — Dừng live

- Dừng một session phải dừng tiến trình FFmpeg.
- Mỗi destination được cập nhật trạng thái.
- API stop có tính idempotent.

### AC-05 — Lỗi từng Page

- UI hiển thị Page nào lỗi và lý do đã chuẩn hóa.
- Lỗi một Page không làm mất cấu hình của Page khác.

## 9. Test tối thiểu

1. Kết nối Facebook login A và chọn Page A.
2. Kết nối Facebook login B và chọn Page B.
3. Xác nhận danh sách có cả A và B.
4. Chọn A + B, nhập nguồn MP4/HLS hợp lệ.
5. Tạo session.
6. Kiểm tra hai Facebook Live Video được tạo.
7. Kiểm tra FFmpeg có hai output.
8. Dừng session và xác nhận cả hai live kết thúc.
9. Thu hồi quyền một Page, kết nối lại và kiểm tra trạng thái lỗi/token refresh.
10. Thử chọn một Page và xác nhận API trả `422`.

## 10. Ngoài phạm vi MVP

- Phát lên hồ sơ cá nhân.
- Webhook bình luận và AI auto-reply production.
- Retry thông minh từng output mà không restart FFmpeg.
- Lập lịch phát.
- Multi-region/high availability.
- Billing theo phút phát.
