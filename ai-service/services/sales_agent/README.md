# Sales Agent Service

FastAPI service bọc một Google ADK agent hội thoại bằng tiếng Việt. Agent tư vấn ngắn gọn, nhận biết ý định mua và thu thập năm trường `product`, `quantity`, `price`, `address`, `phone` trước khi xác nhận đơn.

## Chạy nhanh

Chạy từ thư mục gốc `ai-service`:

```powershell
python -m pip install --upgrade pip
python -m pip install -r requirements/sales-agent.txt
uvicorn services.sales_agent.main:app --reload --port 8002
```

Swagger UI: <http://localhost:8002/docs>.

Kiểm tra health không cần provider key:

```powershell
Invoke-RestMethod http://localhost:8002/health
```

## Cấu hình model

```dotenv
GOOGLE_API_KEY=
GROQ_API_KEY=
SALES_AGENT_PRIMARY_MODEL=gemini-2.0-flash
SALES_AGENT_FALLBACK_MODEL=groq/llama-3.3-70b-versatile
```

- `GOOGLE_API_KEY` dùng cho Gemini model chính.
- Fallback chỉ được kích hoạt khi lỗi model chính chứa `429` hoặc `RESOURCE_EXHAUSTED`.
- Nếu fallback bắt đầu bằng `groq/`, `GROQ_API_KEY` là bắt buộc.
- Các lỗi chính khác trả HTTP `503` để không che giấu lỗi cấu hình/vận hành.

Các model có prefix `groq/`, `openrouter/` và `huggingface/` được đăng ký qua LiteLLM. Nếu đổi provider, phải cấu hình credential tương ứng theo runtime của provider đó.

## API

| Method | Path | Mục đích |
| --- | --- | --- |
| GET | `/health` | Liveness |
| POST | `/v1/chat` | Tạo hoặc tiếp tục hội thoại |
| POST | `/v1/sessions/reset` | Tạo session mới |

Service hiện chưa có client authentication/rate limit. Không public trực tiếp trước khi bổ sung gateway/auth.

### Bắt đầu hội thoại

PowerShell:

```powershell
$body = @{ message = 'Mình muốn mua hai sản phẩm'; session_id = $null } | ConvertTo-Json
$response = Invoke-RestMethod `
  -Method Post `
  -Uri http://localhost:8002/v1/chat `
  -ContentType 'application/json' `
  -Body $body

$response
```

curl:

```bash
curl -X POST http://localhost:8002/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"Mình muốn mua hai sản phẩm","session_id":null}'
```

Response:

```json
{
  "reply": "...",
  "session_id": "...",
  "fallback_used": false
}
```

### Tiếp tục đúng session

Gửi lại `session_id` từ response trước:

```bash
curl -X POST http://localhost:8002/v1/chat \
  -H "Content-Type: application/json" \
  -d '{"message":"Giao đến 123 đường ABC","session_id":"SESSION_ID"}'
```

Nếu bỏ trống, gửi session ID không tồn tại hoặc session đã mất sau restart, runtime tạo session mới.

### Reset hội thoại

```powershell
Invoke-RestMethod -Method Post http://localhost:8002/v1/sessions/reset
```

Endpoint trả một `session_id` mới; client dùng ID này cho lượt chat tiếp theo.

## Agent tools

| Tool | Chức năng |
| --- | --- |
| `save_order_info` | Validate và chuẩn hóa một trường đơn |
| `get_order_status` | Yêu cầu model xem lại các trường còn thiếu |
| `confirm_order` | Validate đủ năm trường và trả object đơn có `status=confirmed` |

Các tool hiện chỉ trả dữ liệu vào luồng hội thoại. **Đơn chưa được ghi vào database, CRM hoặc hệ thống fulfillment.** Nếu tích hợp thật, thêm persistence/idempotency ở infrastructure boundary và không dựa vào text model làm nguồn dữ liệu duy nhất.

## Session và fallback

- Session dùng `InMemorySessionService` của Google ADK.
- Session bị mất khi process restart và không được chia sẻ giữa nhiều replica.
- `SALES_AGENT_USER_ID` mặc định dùng chung một user ID cho runtime.
- Model fallback dùng cùng session service và response đánh dấu `fallback_used=true`.

Production nhiều replica cần durable session adapter hoặc sticky routing, cùng cơ chế phân tách tenant/user rõ ràng.

## Cấu trúc module

```text
agent.py              Instruction và khai báo Google ADK Agent
tools.py              Tool thu thập/validate đơn
api/                  Route, schema và dependency composition
domain/order.py       Order model và validation thuần
infrastructure/       ADK runner, session và fallback provider
config.py             Settings prefix SALES_AGENT_
main.py               FastAPI application factory
```

## Kiểm thử

Từ `ai-service`, cài thêm dependency development rồi chạy:

```powershell
pip install -r requirements/dev.txt
pytest -q tests/unit/test_sales_tools.py
```

Unit test cho tool không cần provider key. Health có thể được kiểm tra không gọi model; `/v1/chat` cần provider credential hợp lệ.

## An toàn dữ liệu

- Địa chỉ và số điện thoại là dữ liệu cá nhân; chỉ thu thập khi có mục đích và cơ sở xử lý rõ ràng.
- Không log prompt/response chứa PII ở môi trường production nếu chưa có redaction và retention policy.
- Thêm xác thực, phân quyền, rate limit, encryption và audit trước khi dùng thật.
- Xác nhận giá/sản phẩm từ catalog tin cậy; agent instruction đã yêu cầu không bịa nhưng prompt không thay thế validation phía server.
