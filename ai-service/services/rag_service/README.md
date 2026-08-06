# RAG Service

FastAPI service chuyển bình luận livestream thành kịch bản tư vấn tuyển sinh khóa tiếng Hàn có grounding. Pipeline lọc comment nhiễu, phân loại intent bằng rule, gom batch, truy xuất knowledge base JSON bằng TF-IDF và gọi OpenAI để sinh response có cấu trúc.

## Chạy nhanh

Chạy từ thư mục gốc `ai-service`:

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements/rag-service.txt
uvicorn services.rag_service.main:app --reload --port 8001
```

Kiểm tra:

```powershell
Invoke-RestMethod http://localhost:8001/health
```

Swagger UI: <http://localhost:8001/docs>.

## Cấu hình

```dotenv
RAG_OPENAI_API_KEY=
RAG_OPENAI_MODEL=gpt-4o-mini
RAG_KNOWLEDGE_BASE_PATH=services/rag_service/resources/knowledge_base.json
```

- Endpoint retrieval không cần API key nhà cung cấp.
- Endpoint sinh kịch bản trả HTTP `503` nếu `RAG_OPENAI_API_KEY` rỗng.
- `RAG_KNOWLEDGE_BASE_PATH` được resolve theo working directory; vì vậy nên khởi động Uvicorn từ `ai-service`.

Service hiện chưa có middleware xác thực client. Phải đặt sau gateway/auth layer trước khi public.

## API

| Method | Path | Provider key | Mục đích |
| --- | --- | --- | --- |
| GET | `/health` | Không | Liveness |
| POST | `/v1/retrieval/search` | Không | Tìm các knowledge chunk liên quan |
| POST | `/v1/scripts/generate` | OpenAI | Chạy toàn bộ comment-to-script pipeline |

### Tìm kiếm knowledge base

PowerShell:

```powershell
$body = @{ query = 'Học phí và lịch học thế nào?'; top_k = 3 } | ConvertTo-Json
Invoke-RestMethod `
  -Method Post `
  -Uri http://localhost:8001/v1/retrieval/search `
  -ContentType 'application/json' `
  -Body $body
```

curl:

```bash
curl -X POST http://localhost:8001/v1/retrieval/search \
  -H "Content-Type: application/json" \
  -d '{"query":"Học phí và lịch học thế nào?","top_k":3}'
```

Kết quả gồm `tag`, nội dung chunk và `score`, giúp giải thích nguồn retrieval.

### Sinh kịch bản từ comment

Sau khi điền `RAG_OPENAI_API_KEY` và restart service:

```bash
curl -X POST http://localhost:8001/v1/scripts/generate \
  -H "Content-Type: application/json" \
  -d '{
    "comments": [
      {"text":"Mình chưa biết gì có học được không?"},
      {"text":"Học phí bao nhiêu ạ?"},
      {"text":"😍😍😍"}
    ],
    "top_k": 3,
    "max_batch_size": 4
  }'
```

Response cho biết số comment nhận vào, số bị lọc, số script sinh ra và metadata như intent, emotion, CTA, confidence, source comments, retrieved tags và latency.

Giới hạn request:

- `comments`: 1–200 phần tử.
- Mỗi comment: 1–1.000 ký tự.
- `top_k`: 1–10, mặc định 3.
- `max_batch_size`: 1–20, mặc định 4.

## Luồng xử lý

```text
comments
  -> normalize và bỏ noise/emoji-only
  -> classify intent bằng regex + priority
  -> batch theo intent, giữ thứ tự intent xuất hiện
  -> TF-IDF retrieval + section keyword boost
  -> OpenAI JSON generation có course context
  -> structured scripts
```

Các intent hiện có: `price`, `course`, `level`, `schedule`, `format`, `teacher`, `topik`, `promotion`, `order`, `policy`, `general` và `noise`.

## Knowledge base

File mặc định: `resources/knowledge_base.json`.

Mỗi top-level key trở thành một retrieval chunk, ví dụ `course_overview`, `class_information`, `tuition_and_offer` và `registration`. Source hiện cố ý đánh dấu học phí, lịch, hình thức, ưu đãi và nhiều chính sách là “chưa được xác nhận”; model được yêu cầu không tự bịa các giá trị còn thiếu hoặc bảo đảm kết quả TOPIK.

Khi cập nhật dữ liệu:

1. Chỉ đưa thông tin đã được đơn vị đào tạo duyệt.
2. Giữ JSON UTF-8 hợp lệ và top-level section có ý nghĩa rõ ràng.
3. Restart service vì repository được cache trong process.
4. Chạy retrieval test với các câu hỏi thực tế.
5. Chạy unit/integration test trước khi release.

File bình luận mẫu nằm tại `examples/comments.json`.

## Cấu trúc module

```text
api/                  Route, schema và dependency composition
application/          SearchKnowledge, GenerateGroundedScripts và ports
domain/               Model, classification và batching policy
infrastructure/       JSON TF-IDF repository và OpenAI adapter
resources/            Knowledge base production/demo
examples/             Comment mẫu
config.py             Settings prefix RAG_
main.py               FastAPI application factory
```

## Kiểm thử

Từ `ai-service` và với `requirements/dev.txt` đã cài:

```powershell
pytest -q tests/unit/test_rag_service.py
pytest -q tests/integration/test_rag_endpoints.py
```

Test dùng generator fake nên không gọi OpenAI.

## Lưu ý production

- OpenAI call hiện chạy đồng bộ trong sync FastAPI route; theo dõi timeout/concurrency khi tải cao.
- Repository nằm trong memory và được nạp một lần; file thay đổi không tự hot-reload.
- Không log hoặc gửi dữ liệu cá nhân nhạy cảm trong comment nếu chưa có cơ sở xử lý phù hợp.
- Thêm auth, rate limit, audit và evaluation trước khi public service.
- Luôn kiểm duyệt kiến thức và prompt khi đổi sang miền sản phẩm khác.
