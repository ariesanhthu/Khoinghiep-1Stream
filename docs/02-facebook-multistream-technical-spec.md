# 1Stream — Đặc tả kỹ thuật Facebook Multi-Page Livestream

| Thuộc tính | Giá trị |
|---|---|
| Tài liệu | Technical Specification |
| Phiên bản | MVP 1.0 |
| Backend | FastAPI, SQLite, HTTPX, Cryptography, FFmpeg |
| Frontend | React, TypeScript, Vite |
| Cổng gateway | `8003` |

## 1. Tổng quan giải pháp

Phân hệ Facebook được triển khai thành một service độc lập tên **Facebook Gateway**. Service này không thực hiện AI generation; nó nhận URL nguồn video đã có, tạo Facebook Live Video cho từng Page và điều phối FFmpeg phát đến nhiều destination.

Thiết kế tách riêng nhằm:

- không đưa Facebook secret/token vào frontend hoặc AI service;
- quản lý lifecycle livestream độc lập;
- dễ thay SQLite bằng PostgreSQL và process local bằng worker ở production;
- tránh mô hình cũ chỉ lưu một account cho mỗi platform.

## 2. Kiến trúc

```mermaid
flowchart LR
    U[Người vận hành] --> FE[React Web]
    FE -->|HTTPS / JSON| GW[Facebook Gateway - FastAPI]
    GW --> SEC[OAuth state + Token encryption]
    GW --> DB[(SQLite MVP)]
    GW --> META[Meta Graph API]
    GW --> FFMPEG[FFmpeg Process Manager]
    AI[1Stream AI Service] -->|Video URL| GW
    FFMPEG --> P1[Facebook Page A]
    FFMPEG --> P2[Facebook Page B]
    FFMPEG --> PN[Facebook Page N]
```

## 3. Thành phần

### 3.1 Frontend

| File | Trách nhiệm |
|---|---|
| `web/src/lib/facebookApi.ts` | Type và HTTP client cho gateway. |
| `web/src/pages/app/FacebookChannelsPage.tsx` | Kết nối, hiển thị và ngắt Facebook Page. |
| `web/src/pages/app/FacebookMultistreamPage.tsx` | Chọn nhiều Page, nhập nguồn, start/stop session. |
| `web/src/routes/index.tsx` | Khai báo route mới. |
| `web/src/components/layout/Sidebar.tsx` | Điều hướng đến hai màn hình Facebook. |

### 3.2 Backend

| File | Trách nhiệm |
|---|---|
| `config.py` | Load và validate biến môi trường. |
| `models.py` | Pydantic request/response và enum trạng thái. |
| `security.py` | Ký OAuth state và mã hóa token. |
| `store.py` | SQLite schema và CRUD channel/session. |
| `facebook_client.py` | OAuth và Graph API client. |
| `stream_manager.py` | Tạo/dừng FFmpeg process. |
| `main.py` | FastAPI endpoints và orchestration. |

### 3.3 Runtime

- `facebook-gateway` chạy trên cổng `8003`.
- SQLite lưu tại `./data/facebook_gateway.db`.
- Docker mount `./data:/app/data` để giữ dữ liệu qua restart.
- Container cài FFmpeg trực tiếp.

## 4. Luồng kết nối Facebook

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant FE as React Web
    participant GW as Facebook Gateway
    participant FB as Facebook OAuth/Graph API
    participant DB as SQLite

    User->>FE: Kết nối Facebook
    FE->>GW: GET /oauth/start?workspace_id=...
    GW->>GW: Tạo state có chữ ký + TTL
    GW-->>FE: authorization_url
    FE->>FB: Chuyển hướng OAuth
    FB-->>GW: callback(code, state)
    GW->>GW: Xác thực state
    GW->>FB: Đổi code lấy user token
    GW->>FB: Lấy Page + Page token
    loop Mỗi Page
        GW->>GW: Mã hóa Page token
        GW->>DB: Upsert theo workspace_id + page_id
    end
    GW-->>FE: Redirect /facebook/channels?facebook=connected
```

### Quy tắc OAuth

- `state` chứa tối thiểu `workspace_id`.
- `state` phải được ký, kiểm tra tính toàn vẹn và hết hạn.
- Page token chỉ được mã hóa/lưu ở backend.
- OAuth có thể lặp lại để bổ sung Page.
- Upsert không xóa các Page không có trong lần OAuth hiện tại.

## 5. Luồng bắt đầu livestream

```mermaid
sequenceDiagram
    actor User as Người vận hành
    participant FE as React Web
    participant GW as Facebook Gateway
    participant DB as SQLite
    participant FB as Graph API
    participant FF as FFmpeg

    User->>FE: Chọn >= 2 Page + nhập nguồn
    FE->>GW: POST /live-sessions
    GW->>GW: Validate request và channel
    GW->>DB: Tạo session preparing
    loop Mỗi channel
        GW->>DB: Lấy và giải mã Page token
        GW->>FB: Tạo Live Video
        FB-->>GW: live_video_id + secure_stream_url (RTMPS)
    end
    GW->>GW: Kiểm tra có >= 2 output
    GW->>FF: Start một process với tee outputs
    GW->>DB: Session streaming
    GW-->>FE: 201 LiveSession
```

## 6. Luồng dừng livestream

1. Load session theo `session_id`.
2. Nếu đã `stopped`, trả kết quả hiện tại.
3. Chuyển session sang `stopping`.
4. Terminate FFmpeg; sau 10 giây chưa dừng thì kill.
5. Với từng destination có `live_video_id`, gọi API kết thúc live.
6. Destination thành công chuyển `stopped`; lỗi chuyển `failed`.
7. Session:
   - `stopped` khi tất cả destination dừng;
   - `partial_failure` khi có ít nhất một destination lỗi.

## 7. Mô hình dữ liệu

### 7.1 FacebookChannel

```ts
interface FacebookChannel {
  channel_id: string
  workspace_id: string
  facebook_page_id: string
  page_name: string
  page_picture_url?: string | null
  status: 'ready' | 'permission_error' | 'token_expired' | 'disconnected'
  connected_at: string
  updated_at: string
}
```

### 7.2 LiveSession

```ts
interface FacebookLiveSession {
  session_id: string
  workspace_id: string
  source_url: string
  title: string
  description: string
  status:
    | 'preparing'
    | 'streaming'
    | 'partial_failure'
    | 'failed'
    | 'stopping'
    | 'stopped'
  destinations: FacebookLiveDestination[]
  created_at: string
  updated_at: string
}
```

### 7.3 LiveDestination

```ts
interface FacebookLiveDestination {
  channel_id: string
  facebook_page_id: string
  page_name: string
  live_video_id?: string | null
  status: 'creating' | 'ready' | 'streaming' | 'failed' | 'stopped'
  error?: string | null
}
```

## 8. SQLite schema

### 8.1 `facebook_channels`

| Cột | Kiểu | Ràng buộc |
|---|---|---|
| `channel_id` | TEXT | Primary key |
| `workspace_id` | TEXT | Not null |
| `facebook_page_id` | TEXT | Not null |
| `page_name` | TEXT | Not null |
| `page_picture_url` | TEXT | Nullable |
| `encrypted_page_token` | TEXT | Not null |
| `status` | TEXT | Not null |
| `connected_at` | TEXT | ISO datetime |
| `updated_at` | TEXT | ISO datetime |

Unique index logic: `UNIQUE(workspace_id, facebook_page_id)`.

### 8.2 `live_sessions`

| Cột | Kiểu | Mô tả |
|---|---|---|
| `session_id` | TEXT | Primary key |
| `workspace_id` | TEXT | Workspace sở hữu session |
| `source_url` | TEXT | URL nguồn FFmpeg |
| `title` | TEXT | Tiêu đề live |
| `description` | TEXT | Mô tả |
| `status` | TEXT | Trạng thái session |
| `destinations_json` | TEXT | Danh sách destination serialized |
| `created_at` | TEXT | ISO datetime |
| `updated_at` | TEXT | ISO datetime |

> MVP serialize destination thành JSON. Production nên chuẩn hóa thành bảng `live_destinations` để query, retry và audit tốt hơn.

## 9. API specification

Base URL local:

```text
http://localhost:8003
```

### 9.1 Health check

```http
GET /health
```

Response `200`:

```json
{
  "status": "ok"
}
```

### 9.2 Bắt đầu OAuth

```http
GET /api/v1/facebook/oauth/start?workspace_id=demo
```

Response `200`:

```json
{
  "authorization_url": "https://www.facebook.com/..."
}
```

Validation:

- `workspace_id`: 1–100 ký tự.

### 9.3 OAuth callback

```http
GET /api/v1/facebook/oauth/callback?code=...&state=...
```

Kết quả:

- Thành công: redirect đến `/facebook/channels?facebook=connected&count=<n>`.
- Thất bại: redirect đến `/facebook/channels?facebook=error&message=<message>`.

### 9.4 Liệt kê Facebook Page

```http
GET /api/v1/facebook/channels?workspace_id=demo
```

Response `200`:

```json
{
  "items": [
    {
      "channel_id": "8ed7...",
      "workspace_id": "demo",
      "facebook_page_id": "123456789",
      "page_name": "1Stream Demo A",
      "page_picture_url": null,
      "status": "ready",
      "connected_at": "2026-08-06T08:00:00Z",
      "updated_at": "2026-08-06T08:00:00Z"
    }
  ]
}
```

### 9.5 Ngắt Page

```http
DELETE /api/v1/facebook/channels/{channel_id}?workspace_id=demo
```

Responses:

- `204`: thành công.
- `404`: channel không tồn tại trong workspace.

### 9.6 Tạo live session

```http
POST /api/v1/facebook/live-sessions
Content-Type: application/json
```

Request:

```json
{
  "workspace_id": "demo",
  "channel_ids": ["channel-a", "channel-b"],
  "source_url": "https://example.com/video.mp4",
  "title": "1Stream Facebook Live",
  "description": "Phát đồng thời trên hai Page"
}
```

Ràng buộc:

| Field | Ràng buộc |
|---|---|
| `workspace_id` | 1–100 ký tự |
| `channel_ids` | 2–10 phần tử, có ít nhất 2 ID khác nhau |
| `source_url` | URL hợp lệ |
| `title` | 1–255 ký tự |
| `description` | Tối đa 5000 ký tự |

Response `201`:

```json
{
  "session_id": "session-uuid",
  "workspace_id": "demo",
  "source_url": "https://example.com/video.mp4",
  "title": "1Stream Facebook Live",
  "description": "Phát đồng thời trên hai Page",
  "status": "streaming",
  "destinations": [
    {
      "channel_id": "channel-a",
      "facebook_page_id": "111",
      "page_name": "Page A",
      "live_video_id": "live-a",
      "status": "streaming",
      "error": null
    },
    {
      "channel_id": "channel-b",
      "facebook_page_id": "222",
      "page_name": "Page B",
      "live_video_id": "live-b",
      "status": "streaming",
      "error": null
    }
  ],
  "created_at": "2026-08-06T08:10:00Z",
  "updated_at": "2026-08-06T08:10:02Z"
}
```

### 9.7 Lấy trạng thái session

```http
GET /api/v1/facebook/live-sessions/{session_id}
```

Responses:

- `200`: `LiveSession`.
- `404`: không tìm thấy session.

### 9.8 Dừng session

```http
POST /api/v1/facebook/live-sessions/{session_id}/stop
```

Responses:

- `200`: session sau khi dừng.
- `404`: không tìm thấy session.

## 10. Ma trận lỗi

| Trường hợp | HTTP | Detail |
|---|---:|---|
| Thiếu hoặc sai kiểu request | 422 | Pydantic validation detail |
| Dưới 2 channel khác nhau | 422 | At least two distinct Facebook channels are required |
| Channel không tồn tại | 404 | Channel not found |
| Channel không ready | 409 | Channel is not ready |
| Session không tồn tại | 404 | Live session not found |
| Facebook Graph API thất bại | 502 | Message chuẩn hóa, không chứa secret |
| FFmpeg không chạy được | 502 | Lỗi executable/source/output đã lọc |

## 11. Trạng thái và chuyển trạng thái

### 11.1 Session

```mermaid
stateDiagram-v2
    [*] --> preparing
    preparing --> streaming: Tạo >=2 destinations + FFmpeg start
    preparing --> failed: Graph API/FFmpeg lỗi
    streaming --> stopping: Stop request
    stopping --> stopped: Tất cả destination dừng
    stopping --> partial_failure: Có destination lỗi
    stopped --> stopped: Stop idempotent
```

### 11.2 Destination

```mermaid
stateDiagram-v2
    [*] --> creating
    creating --> ready: Có live_video_id + secure_stream_url RTMPS
    ready --> streaming: FFmpeg đã start
    creating --> failed: Graph API lỗi
    ready --> failed: FFmpeg start lỗi
    streaming --> stopped: Dừng thành công
    streaming --> failed: Dừng hoặc token lỗi
```

## 12. FFmpeg specification

Gateway chỉ nhận `secure_stream_url` dùng giao thức `rtmps://` từ Meta. URL
ingest không được lưu vào SQLite, trả về frontend hoặc ghi nguyên văn vào log.
Nếu Meta không trả `secure_stream_url`, session bị rollback thay vì hạ cấp về
RTMP không mã hóa.

Pipeline MVP tương đương:

```bash
ffmpeg \
  -hide_banner \
  -loglevel warning \
  -re \
  -i "<source_url>" \
  -map 0:v:0 \
  -map 0:a:0? \
  -c:v libx264 \
  -preset veryfast \
  -tune zerolatency \
  -pix_fmt yuv420p \
  -g 60 \
  -keyint_min 60 \
  -sc_threshold 0 \
  -b:v 4000k \
  -maxrate 4000k \
  -bufsize 8000k \
  -c:a aac \
  -b:a 128k \
  -ar 44100 \
  -f tee \
  "[f=flv:onfail=ignore]<output-a>|[f=flv:onfail=ignore]<output-b>"
```

### Yêu cầu nguồn

- Có video stream.
- Audio là tùy chọn.
- URL phải được container/máy backend truy cập được.
- Với file MP4, `-re` phát theo tốc độ realtime.
- Với nguồn live/HLS, cần kiểm tra độ ổn định và timeout thực tế.

### Hạn chế MVP

- FFmpeg process chỉ được quản lý trong memory.
- Restart gateway làm mất process registry.
- Chưa polling exit code để cập nhật session tự động thành `failed`.
- Chưa retry riêng output bị lỗi.

## 13. Security specification

### 13.1 Secret

Các giá trị sau không được đặt trong frontend:

- Facebook App Secret;
- OAuth/Page access token;
- token encryption key;
- state signing secret;
- destination stream URL.

### 13.2 OAuth state

`SignedState` phải:

- serialize payload;
- ký bằng secret tối thiểu 32 ký tự ngẫu nhiên;
- kiểm tra chữ ký khi callback;
- từ chối state hết hạn hoặc sai chữ ký.

### 13.3 Token encryption

- Sử dụng Fernet key hợp lệ.
- Lưu ciphertext tại cột `encrypted_page_token`.
- Chỉ giải mã ngay trước khi gọi Graph API.
- Khi rotate key ở production, cần quy trình re-encrypt token.

### 13.4 Workspace isolation

MVP nhận `workspace_id` từ query/body để demo. Production phải:

- xác thực người dùng bằng session/JWT;
- lấy workspace từ identity server-side;
- bỏ khả năng client tự khai workspace bất kỳ;
- kiểm tra quyền admin/operator cho từng thao tác.

## 14. Cấu hình

### Backend

| Biến | Bắt buộc | Ý nghĩa |
|---|---|---|
| `FACEBOOK_GATEWAY_FRONTEND_URL` | Có | URL frontend để redirect sau OAuth. |
| `FACEBOOK_GATEWAY_CORS_ORIGINS` | Có | Danh sách origin, phân tách bằng dấu phẩy. |
| `FACEBOOK_GATEWAY_FACEBOOK_APP_ID` | Có | Meta App ID. |
| `FACEBOOK_GATEWAY_FACEBOOK_APP_SECRET` | Có | Meta App Secret. |
| `FACEBOOK_GATEWAY_FACEBOOK_REDIRECT_URI` | Có | Callback URL, phải khớp Meta App. |
| `FACEBOOK_GATEWAY_FACEBOOK_GRAPH_API_VERSION` | Có | Phiên bản API hiện được hỗ trợ. |
| `FACEBOOK_GATEWAY_FACEBOOK_SCOPES` | Có | Scope đã được app phê duyệt. |
| `FACEBOOK_GATEWAY_STATE_SIGNING_SECRET` | Có | Ký OAuth state. |
| `FACEBOOK_GATEWAY_TOKEN_ENCRYPTION_KEY` | Có | Fernet key. |
| `FACEBOOK_GATEWAY_DATABASE_PATH` | Không | Mặc định `./data/facebook_gateway.db`. |
| `FACEBOOK_GATEWAY_FFMPEG_BINARY` | Không | Mặc định `ffmpeg`. |

### Frontend

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `VITE_FACEBOOK_GATEWAY_URL` | `http://localhost:8003` | Base URL gateway. |
| `VITE_WORKSPACE_ID` | `demo` | Workspace demo; production thay bằng identity thực. |

## 15. Testing specification

### 15.1 Unit test

- `CreateLiveSessionRequest` từ chối một channel hoặc ID trùng.
- `SignedState` từ chối state bị sửa/hết hạn.
- `TokenCipher` encrypt/decrypt đúng và từ chối key sai.
- Store upsert cùng Page không tạo duplicate.
- Store không trả channel của workspace khác.
- Stop process không lỗi khi session không có process.

### 15.2 Integration test

Mock Graph API để kiểm tra:

- OAuth callback lưu nhiều Page.
- Tạo hai Live Video và start FFmpeg mock.
- Một Page lỗi làm session `failed`.
- Stop gọi end live cho từng destination.
- Stop lần hai idempotent.

### 15.3 End-to-end test

- Meta test app + hai Page thử nghiệm.
- URL MP4 công khai hoặc URL nội bộ gateway truy cập được.
- Xác nhận hai Page cùng phát nội dung.
- Dừng và kiểm tra cả hai Live Video kết thúc.

## 16. Hướng production

| MVP | Production đề xuất |
|---|---|
| SQLite | PostgreSQL |
| Token key trong env | Secret manager/KMS |
| Process registry trong memory | Worker queue + process supervisor |
| Workspace từ client | Workspace từ authenticated identity |
| Poll thủ công | WebSocket/SSE hoặc polling có backoff |
| Một gateway instance | Stateless API + distributed workers |
| Destination JSON | Bảng destination riêng |
| Log cơ bản | Structured logs + metrics + tracing |

## 17. Các điểm cần hoàn thiện sau MVP

- Cơ chế rollback Live Video đã tạo khi destination sau đó lỗi.
- Cập nhật session khi FFmpeg tự kết thúc bất thường.
- Token health check và chuyển `token_expired`/`permission_error`.
- Retry destination có kiểm soát.
- Webhook hoặc polling trạng thái Facebook Live.
- Xác thực workspace thực tế.
- Test tự động và CI cho gateway/frontend.
