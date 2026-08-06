# 1Stream — Hướng dẫn cài đặt và triển khai Facebook Multi-Page Livestream

Tài liệu này hướng dẫn áp dụng source bundle vào repository `Khoinghiep-1Stream`, cấu hình Facebook Gateway, chạy frontend và kiểm thử livestream trên tối thiểu hai Facebook Page.

## 1. Cấu trúc code được bổ sung

```text
Khoinghiep-1Stream/
├─ docs/
│  ├─ 01-facebook-multistream-requirements.md
│  ├─ 02-facebook-multistream-technical-spec.md
│  └─ 03-facebook-multistream-installation-guide.md
├─ ai-service/
│  ├─ .env.example
│  ├─ docker-compose.yml
│  ├─ requirements/
│  │  └─ facebook-gateway.txt
│  └─ services/
│     └─ facebook_gateway/
│        ├─ __init__.py
│        ├─ config.py
│        ├─ models.py
│        ├─ security.py
│        ├─ store.py
│        ├─ facebook_client.py
│        ├─ stream_manager.py
│        ├─ main.py
│        └─ Dockerfile
└─ web/
   └─ src/
      ├─ lib/facebookApi.ts
      ├─ pages/app/FacebookChannelsPage.tsx
      ├─ pages/app/FacebookMultistreamPage.tsx
      ├─ routes/index.tsx
      └─ components/layout/Sidebar.tsx
```

## 2. Điều kiện cài đặt

### Bắt buộc

- Git.
- Node.js phiên bản tương thích với Vite của repository.
- npm.
- Docker Desktop và Docker Compose, khuyến nghị cho backend.
- Một Meta App đã cấu hình Facebook Login.
- Ít nhất hai Facebook Page dùng để kiểm thử.
- Tài khoản Facebook có quyền quản trị/tạo nội dung trên các Page đó.

### Khi chạy backend không dùng Docker

- Python 3.11 trở lên.
- FFmpeg có trong `PATH`.

### Kiểm tra nhanh trên Windows PowerShell

```powershell
git --version
node --version
npm --version
docker --version
docker compose version
```

Khi chạy local không Docker:

```powershell
python --version
ffmpeg -version
```

## 3. Tạo branch mới

Không cập nhật trực tiếp `main`.

```powershell
cd C:\path\to\Khoinghiep-1Stream
git switch main
git pull origin main
git switch -c agent/facebook-multistream-mvp
```

Kiểm tra:

```powershell
git branch --show-current
```

Kết quả phải là:

```text
agent/facebook-multistream-mvp
```

## 4. Áp dụng source bundle

Giải nén bundle, sau đó chạy một dòng PowerShell:

```powershell
.\apply-overlay.ps1 -Repo "C:\path\to\Khoinghiep-1Stream"
```

Script sẽ copy code vào `docs`, `ai-service` và `web`, không copy chính file hướng dẫn áp dụng.

Kiểm tra file thay đổi:

```powershell
cd C:\path\to\Khoinghiep-1Stream
git status --short
```

## 5. Cấu hình Meta App

### 5.1 Tạo hoặc chọn Meta App

Trong Meta Developer Console:

1. Tạo/chọn app phù hợp với Facebook Login.
2. Bổ sung Facebook Login cho app.
3. Cấu hình App Domain và Privacy Policy URL theo yêu cầu môi trường.
4. Thêm tài khoản thử nghiệm vào app role khi app vẫn ở Development mode.
5. Chuẩn bị App Review trước khi dùng với người ngoài nhóm phát triển.

### 5.2 Redirect URI

Local callback:

```text
http://localhost:8003/api/v1/facebook/oauth/callback
```

Production callback:

```text
https://<gateway-domain>/api/v1/facebook/oauth/callback
```

Giá trị trong Meta App và `FACEBOOK_GATEWAY_FACEBOOK_REDIRECT_URI` phải giống hoàn toàn, gồm scheme, host, port và path.

### 5.3 Graph API version và scope

Không sao chép một phiên bản hoặc danh sách scope cũ từ tutorial. Tại thời điểm cài đặt:

1. Kiểm tra phiên bản Graph API còn được Meta hỗ trợ.
2. Kiểm tra endpoint tạo Live Video cho Facebook Page.
3. Chọn đúng quyền Page/Live mà app thực sự cần.
4. Chỉ điền các scope đã được app phê duyệt.

Điền kết quả vào `.env`:

```env
FACEBOOK_GATEWAY_FACEBOOK_GRAPH_API_VERSION=<current-supported-version>
FACEBOOK_GATEWAY_FACEBOOK_SCOPES=<comma-separated-approved-scopes>
```

Ba permission backend hiện dùng cho luồng Facebook Page là:

```env
FACEBOOK_GATEWAY_FACEBOOK_SCOPES=pages_show_list,pages_read_engagement,pages_manage_posts
```

- `pages_show_list`: lấy danh sách Page và Page access token qua `/me/accounts`;
- `pages_read_engagement` và `pages_manage_posts`: tạo Facebook Live cho Page;
- app phải được bật tính năng Live Video API và có Advanced Access/App Review
  tương ứng trước khi cho người dùng ngoài app roles kết nối.

Code chỉ dùng `secure_stream_url` RTMPS do Meta trả về. Không thêm
`publish_video` vào scope Page trừ khi Meta App Dashboard của chính app yêu cầu
cho một use case khác.

Tại thời điểm cập nhật tài liệu, `.env.example` đặt `v26.0`. Hãy kiểm tra lại
phiên bản đang được Meta hỗ trợ trước mỗi lần deploy thay vì nâng phiên bản mù
quáng.

### 5.4 Điều kiện để test Facebook Live thật

Ngoài permission API, Page/tài khoản phải đủ điều kiện Live do Facebook áp dụng:

- tài khoản đủ tuổi tối thiểu theo chính sách Live hiện hành;
- Page đủ số follower tối thiểu theo chính sách hiện hành;
- người đăng nhập có Facebook access hoặc task access để tạo nội dung;
- khi app ở Development mode, tài khoản test phải nằm trong App Roles;
- khi dùng tài khoản khách hàng, app phải Live và các quyền cần thiết đã qua App
  Review/Advanced Access.

Backend không thể bỏ qua các điều kiện này; Meta sẽ trả lỗi permission/policy và
gateway sẽ đánh dấu channel `permission_error` hoặc rollback session.

## 6. Cấu hình backend

### 6.1 Tạo `.env`

```powershell
cd C:\path\to\Khoinghiep-1Stream\ai-service
Copy-Item .env.example .env
```

### 6.2 Tạo secret ký OAuth state

PowerShell:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Copy kết quả vào:

```env
FACEBOOK_GATEWAY_STATE_SIGNING_SECRET=<generated-secret>
```

### 6.3 Tạo Fernet encryption key

```powershell
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Trường hợp máy chưa có package `cryptography`, dùng Docker:

```powershell
docker run --rm python:3.11-slim sh -c "pip install -q cryptography && python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'"
```

Copy kết quả vào:

```env
FACEBOOK_GATEWAY_TOKEN_ENCRYPTION_KEY=<fernet-key>
```

### 6.4 Cấu hình tối thiểu

Mở `ai-service/.env` và điền:

```env
FACEBOOK_GATEWAY_FRONTEND_URL=http://localhost:5173
FACEBOOK_GATEWAY_CORS_ORIGINS=http://localhost:5173

FACEBOOK_GATEWAY_FACEBOOK_APP_ID=<meta-app-id>
FACEBOOK_GATEWAY_FACEBOOK_APP_SECRET=<meta-app-secret>
FACEBOOK_GATEWAY_FACEBOOK_REDIRECT_URI=http://localhost:8003/api/v1/facebook/oauth/callback
FACEBOOK_GATEWAY_FACEBOOK_GRAPH_API_VERSION=<current-supported-version>
FACEBOOK_GATEWAY_FACEBOOK_SCOPES=<comma-separated-approved-scopes>

FACEBOOK_GATEWAY_STATE_SIGNING_SECRET=<random-secret-at-least-32-characters>
FACEBOOK_GATEWAY_TOKEN_ENCRYPTION_KEY=<fernet-key>
FACEBOOK_GATEWAY_DATABASE_PATH=./data/facebook_gateway.db
FACEBOOK_GATEWAY_FFMPEG_BINARY=ffmpeg
```

Không commit `.env`:

```powershell
git status --short
```

Nếu `.env` xuất hiện trong Git status, bổ sung vào `.gitignore` trước khi commit.

## 7. Chạy backend bằng Docker

### 7.1 Build và chạy riêng Facebook Gateway

```powershell
cd C:\path\to\Khoinghiep-1Stream\ai-service
docker compose up --build facebook-gateway
```

Chạy nền:

```powershell
docker compose up -d --build facebook-gateway
```

### 7.2 Kiểm tra container

```powershell
docker compose ps facebook-gateway
```

Xem log:

```powershell
docker compose logs -f facebook-gateway
```

### 7.3 Health check

```powershell
Invoke-RestMethod http://localhost:8003/health
```

Kết quả:

```text
status
------
ok
```

Hoặc:

```powershell
curl.exe -i http://localhost:8003/health
```

### 7.4 Dừng backend

```powershell
docker compose stop facebook-gateway
```

Xóa container nhưng giữ dữ liệu local trong `ai-service/data`:

```powershell
docker compose down
```

## 8. Chạy backend trực tiếp bằng Python

Dùng cách này khi cần debug code nhanh.

### 8.1 Tạo virtual environment

```powershell
cd C:\path\to\Khoinghiep-1Stream\ai-service
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Nếu PowerShell chặn activate script:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\.venv\Scripts\Activate.ps1
```

### 8.2 Cài dependency

```powershell
python -m pip install --upgrade pip
pip install -r requirements\facebook-gateway.txt
```

FFmpeg phải có trong PATH:

```powershell
ffmpeg -version
```

### 8.3 Chạy gateway

```powershell
uvicorn services.facebook_gateway.main:app --host 0.0.0.0 --port 8003 --reload --no-access-log
```

### 8.4 Kiểm tra code Python

```powershell
python -m compileall -q services\facebook_gateway
```

## 9. Cấu hình frontend

### 9.1 Tạo `web/.env`

```powershell
cd C:\path\to\Khoinghiep-1Stream\web
@"
VITE_FACEBOOK_GATEWAY_URL=http://localhost:8003
VITE_WORKSPACE_ID=demo
"@ | Set-Content .env
```

`VITE_WORKSPACE_ID=demo` chỉ dùng cho MVP. Production phải lấy workspace từ authentication context và backend phải tự xác định workspace.

### 9.2 Cài dependency

```powershell
npm install
```

Repository có các script chính:

```powershell
npm run dev
npm run typecheck
npm run lint
npm run build
npm run preview
```

### 9.3 Chạy frontend

```powershell
npm run dev
```

Mặc định mở:

```text
http://localhost:5173
```

## 10. Kiểm tra code trước khi test thật

### Backend

```powershell
cd C:\path\to\Khoinghiep-1Stream\ai-service
python -m compileall -q services\facebook_gateway
python -m ruff check services\facebook_gateway tests\unit\test_facebook_gateway.py
pytest -q tests\unit\test_facebook_gateway.py
```

### Frontend

```powershell
cd C:\path\to\Khoinghiep-1Stream\web
npm run typecheck
npm run lint
npm run build
```

Không tiếp tục test Facebook thật nếu build/typecheck lỗi.

## 11. Kết nối Facebook Page

### 11.1 Kết nối Page đầu tiên

1. Đăng nhập vào 1Stream.
2. Mở `/facebook/channels`.
3. Chọn **Kết nối Facebook**.
4. Đăng nhập Facebook account A.
5. Cấp quyền cho Page A.
6. Sau callback, xác nhận Page A xuất hiện và trạng thái là `ready`.

### 11.2 Kết nối Page thứ hai

1. Tại `/facebook/channels`, chọn **Kết nối thêm Facebook**.
2. Đăng nhập account B hoặc account có Page khác.
3. Cấp quyền cho Page B.
4. Xác nhận danh sách có cả Page A và Page B.

Kết quả bắt buộc:

- không ghi đè Page A;
- không tạo bản ghi trùng nếu kết nối lại cùng Page;
- không hiển thị Page token trên UI hoặc Network response.

## 12. Chuẩn bị nguồn video

`source_url` phải là URL mà **máy/container chạy gateway** đọc được.

Ví dụ hợp lệ:

- URL MP4 công khai;
- HLS URL;
- URL nội bộ cùng Docker network;
- endpoint của AI service trả nội dung video trực tiếp.

Không dùng đường dẫn Windows như:

```text
C:\video\output.mp4
```

vì container Linux không truy cập trực tiếp đường dẫn đó.

### Test nhanh URL bằng FFmpeg trong container

```powershell
docker compose exec facebook-gateway ffmpeg -hide_banner -v error -i "<source-url>" -t 3 -f null -
```

Không có error nghĩa là gateway đọc được nguồn.

## 13. Bắt đầu livestream trên hai Page

1. Mở `/facebook/multistream`.
2. Chọn Page A và Page B.
3. Nhập `source_url`.
4. Nhập tiêu đề.
5. Nhập mô tả nếu cần.
6. Chọn **Bắt đầu trên 2 Page**.
7. Xác nhận session chuyển `streaming`.
8. Xác nhận từng destination chuyển `streaming`.
9. Mở Facebook Page A và B để kiểm tra live.

## 14. Dừng livestream

1. Tại màn hình session, chọn **Dừng toàn bộ**.
2. Chờ API trả kết quả.
3. Xác nhận session là:
   - `stopped`: tất cả đầu ra dừng thành công;
   - `partial_failure`: có ít nhất một Page dừng lỗi.
4. Kiểm tra Facebook Page thực tế.

## 15. Smoke test API bằng PowerShell

### 15.1 Health

```powershell
Invoke-RestMethod http://localhost:8003/health
```

### 15.2 Danh sách channel

```powershell
Invoke-RestMethod "http://localhost:8003/api/v1/facebook/channels?workspace_id=demo"
```

### 15.3 Test validate dưới hai Page

```powershell
$body = @{ workspace_id = "demo"; channel_ids = @("only-one-channel"); source_url = "https://example.com/video.mp4"; title = "Test"; description = "" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://localhost:8003/api/v1/facebook/live-sessions" -ContentType "application/json" -Body $body
```

Kỳ vọng: HTTP `422`.

### 15.4 Tạo session thật

Thay `channel-a`, `channel-b` bằng ID lấy từ API channels:

```powershell
$body = @{ workspace_id = "demo"; channel_ids = @("channel-a", "channel-b"); source_url = "https://example.com/video.mp4"; title = "1Stream test"; description = "Test two Facebook Pages" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "http://localhost:8003/api/v1/facebook/live-sessions" -ContentType "application/json" -Body $body
```

### 15.5 Dừng session

```powershell
Invoke-RestMethod -Method Post "http://localhost:8003/api/v1/facebook/live-sessions/<session-id>/stop"
```

## 16. Troubleshooting

### 16.1 Gateway không khởi động vì validation error

Triệu chứng:

```text
ValidationError: FACEBOOK_GATEWAY_...
```

Nguyên nhân: thiếu biến môi trường bắt buộc.

Kiểm tra:

```powershell
Get-Content .env | Select-String "FACEBOOK_GATEWAY_"
```

### 16.2 `InvalidToken` hoặc lỗi Fernet

Nguyên nhân:

- key không đúng định dạng;
- đổi encryption key sau khi database đã có token;
- copy thiếu ký tự `=` cuối key.

Cách xử lý môi trường test:

```powershell
docker compose down
Remove-Item .\data\facebook_gateway.db -ErrorAction SilentlyContinue
```

Tạo lại key và kết nối lại Page. Không xóa database production theo cách này.

### 16.3 OAuth redirect URI mismatch

Kiểm tra ba nơi phải giống nhau:

- Meta App Valid OAuth Redirect URI;
- `FACEBOOK_GATEWAY_FACEBOOK_REDIRECT_URI`;
- URL gateway thực tế.

Không trộn `localhost`, `127.0.0.1`, HTTP và HTTPS.

### 16.4 CORS error trên frontend

Điền đúng origin, không thêm path:

```env
FACEBOOK_GATEWAY_CORS_ORIGINS=http://localhost:5173
```

Không dùng:

```env
FACEBOOK_GATEWAY_CORS_ORIGINS=http://localhost:5173/facebook/channels
```

Restart gateway sau khi đổi `.env`:

```powershell
docker compose up -d --build facebook-gateway
```

### 16.5 OAuth thành công nhưng không có Page

Kiểm tra:

- account có quyền trên Page;
- app đã yêu cầu đúng scope;
- người dùng đã cấp quyền cho đúng Page;
- app role/App Review;
- phiên bản Graph API hiện tại.

### 16.6 API trả `Channel is not ready`

Channel đang ở trạng thái lỗi/token hết hạn. Ngắt và kết nối lại Page, sau đó kiểm tra quyền.

### 16.7 FFmpeg báo không đọc được nguồn

Chạy:

```powershell
docker compose exec facebook-gateway ffmpeg -hide_banner -v error -i "<source-url>" -t 3 -f null -
```

Kiểm tra:

- URL có thật sự public hoặc truy cập được từ container;
- URL có hết hạn;
- DNS/firewall;
- codec/format;
- source server có chặn User-Agent/IP.

### 16.8 FFmpeg executable not found khi chạy Python local

```powershell
where.exe ffmpeg
```

Nếu không có kết quả, cài FFmpeg và mở terminal mới, hoặc đặt:

```env
FACEBOOK_GATEWAY_FFMPEG_BINARY=C:\path\to\ffmpeg.exe
```

### 16.9 Một Page phát, Page còn lại lỗi

Kiểm tra log gateway:

```powershell
docker compose logs --tail 200 facebook-gateway
```

Đối chiếu:

- quyền từng Page;
- trạng thái từng destination;
- lỗi Graph API;
- stream URL còn hiệu lực;
- trạng thái Facebook Live Video.

## 17. Checklist bảo mật trước commit

- [ ] Không commit `ai-service/.env`.
- [ ] Không commit `web/.env` nếu chứa cấu hình riêng môi trường.
- [ ] Không có App Secret trong TypeScript.
- [ ] Không log Page access token.
- [ ] Không log destination stream URL.
- [ ] State signing secret đủ dài và ngẫu nhiên.
- [ ] Fernet key hợp lệ và được lưu an toàn.
- [ ] Production dùng HTTPS.
- [ ] CORS không dùng `*` cùng credential.
- [ ] Workspace không còn lấy trực tiếp từ client khi production.

## 18. Commit và push branch

Sau khi kiểm tra:

```powershell
cd C:\path\to\Khoinghiep-1Stream
git status
git add docs ai-service web
git commit -m "feat: add Facebook multi-Page livestream MVP"
git push -u origin agent/facebook-multistream-mvp
```

Không dùng:

```powershell
git add .
```

khi chưa kiểm tra vì repository có thể chứa file output, model hoặc secret không nên commit.

## 19. Nội dung Pull Request đề xuất

### Title

```text
feat: add Facebook multi-Page livestream MVP
```

### Summary

```markdown
## Summary

- add Facebook OAuth and Page channel management;
- support connecting Pages from multiple Facebook logins;
- require at least two distinct Pages per live session;
- add encrypted Page-token storage;
- add FastAPI Facebook Gateway and FFmpeg multi-output fan-out;
- add Facebook channel and multistream frontend screens;
- add Docker/env configuration and implementation documentation.

## Validation

- Python compile check for `services/facebook_gateway`;
- frontend typecheck, lint and build;
- gateway health check;
- manual OAuth with two test Pages;
- manual start/stop test with two destinations.

## Production follow-up

- Meta App Review and approved permissions;
- authenticated workspace resolution;
- PostgreSQL and secret manager;
- worker/process supervisor;
- automated integration and E2E tests.
```

## 20. Release checklist

- [ ] Meta redirect URI đúng môi trường.
- [ ] Graph API version còn được hỗ trợ.
- [ ] Scope đúng và đã được phê duyệt.
- [ ] Gateway health check thành công.
- [ ] Frontend build thành công.
- [ ] Kết nối được Page A.
- [ ] Kết nối được Page B.
- [ ] Danh sách không ghi đè Page.
- [ ] Bắt đầu được session hai Page.
- [ ] Cả hai destination hiển thị `streaming`.
- [ ] Dừng được toàn bộ session.
- [ ] Không có secret/token trong log hoặc frontend.
