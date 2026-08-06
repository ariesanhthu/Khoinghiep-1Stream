# 1Stream AI Services

Backend monorepo cho 1Stream, gồm ba FastAPI service có thể cài đặt, kiểm thử và triển khai độc lập. Source tổ chức theo Clean Architecture: transport API gọi application use case; application chỉ phụ thuộc domain/port; infrastructure hiện thực database, storage và model provider.

## Các service

| Service | Cổng | Trách nhiệm | Credential ngoài |
| --- | ---: | --- | --- |
| AI API | 8000 | Job video/TTS, media storage, WebSocket và pipeline livestream | Không cần cho mock; tùy chọn Gemini/ComfyUI/OmniVoice |
| RAG service | 8001 | Lọc/phân loại comment, TF-IDF retrieval, sinh kịch bản có grounding | Chỉ cần `RAG_OPENAI_API_KEY` khi sinh kịch bản |
| Sales agent | 8002 | Hội thoại bán hàng có session và thu thập thông tin đơn | `GOOGLE_API_KEY`; Groq là fallback khi hết quota |

Frontend nằm ở `../web` và chưa được nối trực tiếp với các service này.

## Kiến trúc tổng quan

```text
Client
  ├── AI API :8000 ── SQLite + local media + model adapters
  ├── RAG :8001 ───── JSON knowledge base + OpenAI adapter
  └── Sales :8002 ─── Google ADK in-memory sessions + Gemini/Groq
```

Quy tắc phụ thuộc trong từng service:

```text
api -> application -> domain
                    <- infrastructure
```

Xem [System Architecture](docs/architecture.md) để đọc boundary, transaction và các quyết định thiết kế.

## Yêu cầu

- Python 3.11.
- `pip` và virtual environment.
- Docker Engine/Desktop có Compose v2 nếu chạy container.
- FFmpeg cho pipeline media cục bộ; GPU NVIDIA/CUDA chỉ cần khi bật ComfyUI/OmniVoice/Wav2Lip.

Luôn chạy lệnh Python/Uvicorn từ thư mục `ai-service` để đường dẫn database, knowledge base và workflow JSON được resolve đúng.

## Cài đặt đầy đủ

PowerShell:

```powershell
cd ai-service
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

macOS/Linux:

```bash
cd ai-service
python3.11 -m pip install --upgrade pip
python3.11 -m pip install -r requirements.txt
```

`requirements.txt` cài cả ba service và công cụ development. Nếu chỉ làm một service, dùng file riêng:

```powershell
pip install -r requirements/ai-api.txt
pip install -r requirements/rag-service.txt
pip install -r requirements/sales-agent.txt
pip install -r requirements/dev.txt
```

## Cấu hình môi trường

File `.env.example` là danh mục biến cấu hình. Chỉ đặt credential cho adapter cần dùng, ưu tiên biến môi trường của terminal hoặc secret store của nền tảng triển khai. Không commit API key/secret.

Cấu hình tối thiểu khi phát triển bằng PowerShell:

```powershell
$env:AI_API_DEBUG = 'true'
$env:AI_API_API_KEY_SECRET = 'mot-secret-ngau-nhien-du-dai'
$env:AI_API_JWT_SECRET_KEY = 'mot-jwt-secret-khac'
$env:AI_API_CORS_ORIGINS = 'http://localhost:5173'
```

Các nhóm biến chính:

| Prefix/biến | Dùng cho |
| --- | --- |
| `AI_API_*` | Database, storage, auth, CORS và pipeline media |
| `AI_API_GEMINI_API_KEY` | Google GenAI cho pipeline livestream |
| `AI_API_COMFYUI_*` | ComfyUI cục bộ/proxy |
| `AI_API_OMNIVOICE_*` | Clone một giọng tham chiếu |
| `RAG_OPENAI_*` | Model sinh kịch bản của RAG service |
| `GOOGLE_API_KEY` | Model Gemini chính của sales agent |
| `GROQ_API_KEY` | Fallback của sales agent khi model chính hết quota |
| `SALES_AGENT_*` | Tên model và user ID của agent runtime |

Giá trị `AI_API_CORS_ORIGINS` chấp nhận danh sách phân cách bằng dấu phẩy hoặc JSON array.

## Chạy cục bộ

Mở ba terminal tại `ai-service`, kích hoạt cùng virtual environment rồi chạy:

```powershell
uvicorn services.ai_api.main:app --reload --port 8000
```

```powershell
uvicorn services.rag_service.main:app --reload --port 8001
```

```powershell
uvicorn services.sales_agent.main:app --reload --port 8002
```

Kiểm tra health:

```powershell
Invoke-RestMethod http://localhost:8000/health
Invoke-RestMethod http://localhost:8001/health
Invoke-RestMethod http://localhost:8002/health
```

OpenAPI:

- AI API: <http://localhost:8000/docs> khi `AI_API_DEBUG=true`.
- RAG: <http://localhost:8001/docs>.
- Sales agent: <http://localhost:8002/docs>.

## Chạy bằng Docker Compose

```powershell
docker compose config --quiet
docker compose up --build
```

Compose build ba image và map cổng `8000–8002`. Dừng và dọn container/network:

```powershell
docker compose down
```

Các image hiện tại là CPU image và không đóng gói model/checkpoint GPU.

## Khả năng chạy không cần provider key

Sau khi cài dependency, các phần sau hoạt động không cần khóa trả phí:

- `/health`, `/readiness` và OpenAPI.
- Video/TTS REST/WebSocket cơ bản của AI API vì composition root đang inject `MockVideoGenerator` và `MockTTSEngine`.
- Lưu job bằng SQLite và phục vụ output từ local storage.
- `POST /v1/retrieval/search` của RAG service.
- Unit/integration test.

Các phần cần cấu hình thêm:

- `POST /v1/scripts/generate`: cần `RAG_OPENAI_API_KEY`.
- `POST /v1/chat`: cần credential của model chính; fallback Groq cần `GROQ_API_KEY`.
- Pipeline livestream chất lượng cao: cần các provider/model được mô tả trong [Local GPU Pipeline](docs/comfyui-local-pipeline.md).

## Endpoint chính

| Service | Method | Path |
| --- | --- | --- |
| AI API | GET | `/health`, `/readiness` |
| AI API | POST | `/v1/video/generate` |
| AI API | POST | `/v1/video/livestream/jobs` |
| AI API | GET | `/v1/video/livestream/jobs/{job_id}/outputs` |
| AI API | POST | `/v1/tts/synthesize` |
| AI API | GET | `/v1/jobs/{job_id}` |
| AI API | WS | `/v1/ws/video/generate`, `/v1/ws/tts/stream` |
| RAG | POST | `/v1/retrieval/search`, `/v1/scripts/generate` |
| Sales | POST | `/v1/chat`, `/v1/sessions/reset` |

Các endpoint sinh media và đọc job của AI API yêu cầu header:

```text
X-API-Key: <giá trị AI_API_API_KEY_SECRET>
```

Xem payload/response mẫu tại [API Reference](docs/api-reference.md).

## Kiểm thử và quality gate

```powershell
ruff check services tests
python -m compileall -q services scripts tests
pytest -q
```

Chạy nhóm cụ thể:

```powershell
pytest -q tests/unit
pytest -q tests/integration
```

Test thay provider trả phí bằng fake/mock và dùng SQLite tách biệt, nên không cần API key hay network.

## Cấu trúc source

```text
services/
  ai_api/              Media orchestration và job persistence
  rag_service/         Comment RAG và knowledge base
  sales_agent/         Google ADK sales agent
requirements/          Dependency theo service và GPU profile
tests/                 Unit và integration tests
scripts/               Demo pipeline và launcher ComfyUI
input/                 Master script/ảnh mẫu cho media demo
notebooks/             Colab host và notebook tham khảo OmniVoice
docs/                  Kiến trúc, API, development, GPU và CI/CD
```

## Pipeline livestream GPU

Đây là nhánh tùy chọn, không cần để chạy test hoặc API mock:

1. Cài PyTorch tương thích driver/CUDA trước.
2. Cài `pip install -r requirements/gpu-local.txt`.
3. Chuẩn bị ComfyUI, custom nodes và checkpoint theo tài liệu.
4. Bật `AI_API_COMFYUI_ENABLED`/`AI_API_OMNIVOICE_ENABLED` trong môi trường chạy.
5. Chạy API hoặc `python scripts/demo_livestream_pipeline.py`.

Chi tiết model, VRAM và lệnh demo nằm trong [Local GPU Media Pipeline](docs/comfyui-local-pipeline.md). Notebook Colab được hướng dẫn tại [Colab Deployment](docs/colab-deployment.md).

## CI/CD

- Workflow `CI` chạy dependency check, Ruff, compile và pytest trên Python 3.11.
- Sau CI thành công trên `main`, workflow publish build một image cho mỗi service và đẩy lên GHCR với tag `latest` và `sha-<commit>`.
- Dependabot theo dõi pip và GitHub Actions hàng tuần.

Xem [CI/CD and Release Operations](docs/ci-cd.md) để biết trigger, quyền và rollback.

## Tài liệu

- [AI API](services/ai_api/README.md)
- [RAG service](services/rag_service/README.md)
- [Sales agent](services/sales_agent/README.md)
- [System Architecture](docs/architecture.md)
- [AI and Agent Engineering](docs/ai-engineering.md)
- [API Reference](docs/api-reference.md)
- [Development Guide](docs/development.md)
- [Local GPU Pipeline](docs/comfyui-local-pipeline.md)
- [Colab Deployment](docs/colab-deployment.md)
- [CI/CD](docs/ci-cd.md)

## Lưu ý production

- Thay secret mẫu, bật HTTPS và đặt service sau gateway/reverse proxy.
- RAG và sales endpoints hiện chưa có auth middleware; phải bảo vệ trước khi public.
- Local file storage và SQLite phù hợp demo/một process, không phù hợp scale ngang trực tiếp.
- Session sales agent nằm trong memory; restart process sẽ mất session.
- Không dùng audio/ảnh tham chiếu nếu chưa có quyền và sự đồng ý của chủ thể.
