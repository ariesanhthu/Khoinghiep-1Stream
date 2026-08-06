# AI API

FastAPI service điều phối job sinh video, text-to-speech và video livestream theo micro-scene. Service lưu trạng thái job bằng SQLite, lưu media trên filesystem và phục vụ output qua `/outputs`.

## Chạy nhanh

Chạy từ thư mục gốc `ai-service`:

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements/ai-api.txt
uvicorn services.ai_api.main:app --reload --port 8000
```

Trước khi chạy, đặt ít nhất các biến sau trong PowerShell:

```powershell
$env:AI_API_DEBUG = 'true'
$env:AI_API_API_KEY_SECRET = 'thay-bang-secret-ngau-nhien'
$env:AI_API_JWT_SECRET_KEY = 'thay-bang-secret-khac'
$env:AI_API_CORS_ORIGINS = 'http://localhost:5173'
```

Kiểm tra:

```powershell
Invoke-RestMethod http://localhost:8000/health
Invoke-RestMethod http://localhost:8000/readiness
```

Swagger UI ở <http://localhost:8000/docs> chỉ được bật khi `AI_API_DEBUG=true`.

## Chế độ xử lý

| Luồng | Adapter mặc định | Cấu hình thêm |
| --- | --- | --- |
| `/v1/video/generate` | `MockVideoGenerator` | Không |
| `/v1/tts/synthesize` | `MockTTSEngine` | Không |
| WebSocket video/TTS | Cùng mock adapter | `AI_API_API_KEY_SECRET` để authenticate |
| Livestream micro-scene | FFmpeg/local fallback và adapter tùy chọn | Có thể bật Gemini, ComfyUI, OmniVoice, Wav2Lip |

Credential Gemini hoặc ComfyUI không tự thay adapter của endpoint video/TTS cơ bản; chúng được composition root sử dụng cho pipeline livestream.

## Xác thực

Các endpoint sinh media, output livestream và job status yêu cầu:

```text
X-API-Key: <AI_API_API_KEY_SECRET>
```

Health, readiness, danh sách voice và video config hiện không yêu cầu key. WebSocket phải gửi message `authenticate` trước message nghiệp vụ.

Không dùng giá trị mặc định `change-me-in-production` hoặc secret trong `.env.example` khi triển khai.

## REST API

| Method | Path | Auth | Mục đích |
| --- | --- | --- | --- |
| GET | `/health` | Không | Liveness |
| GET | `/readiness` | Không | Kiểm tra adapter video/TTS |
| GET | `/v1/video/config` | Không | Cấu hình video mock hỗ trợ |
| POST | `/v1/video/generate` | API key | Sinh video batch |
| POST | `/v1/video/livestream/jobs` | API key | Upload ảnh/script và tạo background job |
| GET | `/v1/video/livestream/jobs/{id}/outputs` | API key | Scene outputs và final video |
| GET | `/v1/tts/voices` | Không | Danh sách voice |
| POST | `/v1/tts/synthesize` | API key | Sinh audio batch |
| GET | `/v1/jobs/{id}` | API key | Trạng thái/progress job |

### Ví dụ TTS

PowerShell:

```powershell
$headers = @{ 'X-API-Key' = 'thay-bang-secret-ngau-nhien' }
$body = @{
  text = 'Xin chào từ 1Stream'
  voice = 'vi-female-01'
  language = 'vi'
  audio_format = 'wav'
} | ConvertTo-Json

Invoke-RestMethod `
  -Method Post `
  -Uri http://localhost:8000/v1/tts/synthesize `
  -Headers $headers `
  -ContentType 'application/json' `
  -Body $body
```

curl:

```bash
curl -X POST http://localhost:8000/v1/tts/synthesize \
  -H "Content-Type: application/json" \
  -H "X-API-Key: thay-bang-secret-ngau-nhien" \
  -d '{"text":"Xin chào từ 1Stream","voice":"vi-female-01"}'
```

Response chứa URL tương đối dưới `/outputs/audio/`.

### Ví dụ video mock

```bash
curl -X POST http://localhost:8000/v1/video/generate \
  -H "Content-Type: application/json" \
  -H "X-API-Key: thay-bang-secret-ngau-nhien" \
  -d '{"prompt":"Giảng viên giới thiệu khóa học trong studio","width":512,"height":512,"num_frames":16,"fps":24}'
```

### Tạo job livestream

`script` dạng form text và `master_script` dạng file JSON UTF-8 là hai lựa chọn thay thế nhau. `model_image` là bắt buộc; audio tham chiếu là tùy chọn.

```bash
curl -X POST http://localhost:8000/v1/video/livestream/jobs \
  -H "X-API-Key: thay-bang-secret-ngau-nhien" \
  -F "product_name=Khóa tiếng Hàn sơ cấp" \
  -F "product_description=Bài tự giới thiệu" \
  -F "brand_style=clean educational livestream" \
  -F "master_script=@input/master_script_test.json;type=application/json" \
  -F "model_image=@input/teacher.png"
```

Response trả `job_id`, `status_url` và `outputs_url`. Poll hai URL sau với cùng header API key:

```bash
curl -H "X-API-Key: thay-bang-secret-ngau-nhien" \
  http://localhost:8000/v1/jobs/JOB_ID

curl -H "X-API-Key: thay-bang-secret-ngau-nhien" \
  http://localhost:8000/v1/video/livestream/jobs/JOB_ID/outputs
```

## WebSocket

Endpoint:

- `ws://localhost:8000/v1/ws/video/generate`
- `ws://localhost:8000/v1/ws/tts/stream`

Handshake nghiệp vụ:

```json
{"type":"authenticate","api_key":"thay-bang-secret-ngau-nhien"}
```

Video request:

```json
{"type":"generate","prompt":"A presenter in a studio","config":{"width":512,"height":512,"num_frames":16,"fps":24}}
```

TTS request:

```json
{"type":"synthesize","text":"Xin chào","voice":"default","language":"vi","format":"wav"}
```

Server trả các message `authenticated`, `progress`, `frame_chunk`/`audio_chunk`, `complete` hoặc `error`. Dữ liệu chunk được base64-encode trong JSON. Có thể gửi `{"type":"ping"}` để nhận `pong`.

## Persistence và output

Database và media storage được cấu hình bằng `AI_API_DATABASE_URL` và `AI_API_STORAGE_LOCAL_PATH`. Khi app start, service tự khởi tạo persistence, nơi lưu media và static endpoint `/outputs`. Xóa database hoặc media runtime sẽ làm mất lịch sử job hay kết quả tương ứng; hãy sao lưu trước khi dọn dữ liệu.

## Pipeline livestream nâng cao

Các nhóm cấu hình:

- `AI_API_GEMINI_*`: prompt enhancement, Imagen/Veo.
- `AI_API_COMFYUI_*`: Qwen/Flux image workflow và Wan video workflow.
- `AI_API_OMNIVOICE_*`: single-speaker voice clone.
- `AI_API_LIVESTREAM_*` và `AI_API_WAV2LIP_*`: kích thước, FPS, voice và lip-sync.

Cài profile GPU sau khi đã cài PyTorch đúng CUDA:

```powershell
pip install -r requirements/gpu-local.txt
```

Xem danh sách model/checkpoint, VRAM và lệnh demo tại [Local GPU Media Pipeline](../../docs/comfyui-local-pipeline.md). Không dùng voice reference nếu chưa có sự đồng ý của chủ thể.

## Cấu trúc module

```text
api/                 FastAPI routes, schema, middleware và dependency wiring
application/         DTO, ports và use case
domain/              Entity, enum, exception và interface thuần nghiệp vụ
infrastructure/      Model adapters, SQLite repository và local storage
config.py            Pydantic settings với prefix AI_API_
main.py              Application factory/composition root
```

## Kiểm thử

Từ `ai-service`:

```powershell
pytest -q tests/unit/test_tts_usecase.py tests/unit/test_video_usecase.py
pytest -q tests/integration/test_endpoints.py
```

Toàn bộ quality gate:

```powershell
ruff check services tests
python -m compileall -q services tests
pytest -q
```

## Lưu ý production

- Rate limit hiện là in-memory theo process (`60` request/`60` giây); cần shared limiter khi scale ngang.
- SQLite/local storage phù hợp demo và single instance. Production nên dùng database/object storage bền vững.
- Background task chạy trong process API; restart có thể làm gián đoạn job livestream.
- Chỉ bật CORS cho origin cần thiết và đặt service sau HTTPS.
- JWT helper đã có trong core nhưng các route hiện dùng API key, chưa có user auth hoàn chỉnh.
