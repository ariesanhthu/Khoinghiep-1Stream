# 1Stream

1Stream là prototype nền tảng AI hỗ trợ đội ngũ giáo dục chuẩn bị nội dung, mô phỏng phiên livestream tư vấn tuyển sinh và xử lý hội thoại/đơn hàng. Repository gồm giao diện web, ba dịch vụ AI độc lập và bộ hồ sơ business plan.

## Trạng thái hiện tại

- `web/` là frontend demo chạy bằng dữ liệu mẫu. Đăng nhập, kết nối nền tảng, phiên live và các thư viện được lưu trong `localStorage`; frontend **chưa gọi trực tiếp** các backend API.
- `ai-service/` là backend FastAPI gồm AI API, RAG service và sales agent. Ba service có thể chạy riêng hoặc bằng Docker Compose.
- Video/TTS cơ bản của AI API đang dùng adapter mock. Pipeline livestream có thể bật Gemini, ComfyUI, OmniVoice và Wav2Lip bằng biến môi trường.
- `report/` chứa source LaTeX của business plan và chương tài chính PA4.

## Cấu trúc repository

| Đường dẫn | Nội dung | Hướng dẫn |
| --- | --- | --- |
| `web/` | React 19, TypeScript, Vite, Zustand, Tailwind CSS | [Frontend](web/README.md) |
| `ai-service/` | Monorepo Python/FastAPI cho ba backend service | [Backend](ai-service/README.md) |
| `ai-service/services/ai_api/` | Điều phối job video, TTS và pipeline livestream | [AI API](ai-service/services/ai_api/README.md) |
| `ai-service/services/rag_service/` | Phân loại bình luận, truy xuất tri thức và sinh kịch bản | [RAG service](ai-service/services/rag_service/README.md) |
| `ai-service/services/sales_agent/` | Sales agent có session, chạy trên Google ADK | [Sales agent](ai-service/services/sales_agent/README.md) |
| `report/BUSINESS PLAN DOCUMENT/` | Business plan PA1–PA4 đầy đủ | [Business plan](report/BUSINESS%20PLAN%20DOCUMENT/README.md) |
| `report/PA4_1Stream_LaTeX/` | Bản PA4 độc lập | [PA4](report/PA4_1Stream_LaTeX/README.md) |

## Yêu cầu môi trường

| Thành phần | Yêu cầu |
| --- | --- |
| Frontend | Node.js `^20.19.0` hoặc `>=22.12.0`, npm |
| Backend | Python 3.11 |
| Docker | Docker Engine/Desktop có Compose v2, không bắt buộc |
| Media pipeline | FFmpeg và `ffprobe` trong `PATH` |
| Báo cáo | MiKTeX hoặc TeX Live có XeLaTeX; Biber cho business plan đầy đủ |

## Chạy nhanh frontend

```powershell
cd web
npm install
npm run dev
```

Mở <http://localhost:5173>. Form đăng nhập là mô phỏng: nhập tên hoặc email bất kỳ để vào ứng dụng; mật khẩu không được gửi đến server.

`package-lock.json` hiện chưa đồng bộ hoàn toàn với `package.json`, vì vậy `npm ci` có thể báo thiếu package. Dùng `npm install` với trạng thái repository hiện tại. Khi chuẩn hóa lockfile cho CI, chạy `npm install`, review thay đổi của lockfile và commit cùng `package.json`; sau đó mới dùng lại `npm ci`.

## Chạy backend cục bộ

Các lệnh sau được chạy từ thư mục `ai-service`:

```powershell
cd ai-service
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Các biến hỗ trợ được liệt kê trong `.env.example`. Trước khi chạy, tối thiểu hãy đặt API secret; nếu tích hợp frontend và backend trong quá trình phát triển, đặt thêm CORS origin:

```powershell
$env:AI_API_API_KEY_SECRET = 'mot-secret-ngau-nhien-du-dai'
$env:AI_API_CORS_ORIGINS = 'http://localhost:5173'
```

Mở ba terminal, kích hoạt cùng virtual environment và chạy:

```powershell
uvicorn services.ai_api.main:app --reload --port 8000
uvicorn services.rag_service.main:app --reload --port 8001
uvicorn services.sales_agent.main:app --reload --port 8002
```

Các địa chỉ kiểm tra:

- AI API: <http://localhost:8000/health>; Swagger tại `/docs` khi `AI_API_DEBUG=true`.
- RAG service: <http://localhost:8001/health> và <http://localhost:8001/docs>.
- Sales agent: <http://localhost:8002/health> và <http://localhost:8002/docs>.

Không có API key nhà cung cấp vẫn chạy được health check, adapter video/TTS mock và endpoint tìm kiếm tri thức RAG. Sinh kịch bản RAG cần `RAG_OPENAI_API_KEY`; chat sales agent cần `GOOGLE_API_KEY`, và `GROQ_API_KEY` chỉ dùng khi model chính hết quota.

### Chạy bằng Docker

```powershell
cd ai-service
docker compose up --build
```

Dừng stack bằng `Ctrl+C`, sau đó chạy `docker compose down` nếu cần xóa container/network do Compose tạo.

## Kiểm tra chất lượng

Frontend:

```powershell
cd web
npm run typecheck
npm run lint
npm run build
```

Backend:

```powershell
cd ai-service
ruff check services tests
python -m compileall -q services scripts tests
pytest -q
```

Test backend dùng fake/mock cho nhà cung cấp trả phí nên không cần API key và không cần gọi mạng.

## Bảo mật và dữ liệu

- Không commit API key, audio tham chiếu giọng nói hoặc dữ liệu cá nhân của khách hàng.
- Chỉ dùng ảnh/giọng nói khi có quyền và sự đồng ý phù hợp.
- Sales agent hiện giữ session trong bộ nhớ và chưa lưu đơn vào database; không xem đây là hệ thống xử lý đơn production.
- Frontend là demo phía client. Cơ chế đăng nhập hiện tại không phải xác thực bảo mật.
- Khi public AI API, thay secret mẫu, giới hạn CORS và đặt service sau HTTPS/reverse proxy.

## Tài liệu sâu hơn

- [Kiến trúc backend](ai-service/docs/architecture.md)
- [API reference](ai-service/docs/api-reference.md)
- [Hướng dẫn phát triển backend](ai-service/docs/development.md)
- [Pipeline GPU cục bộ](ai-service/docs/comfyui-local-pipeline.md)
- [Triển khai Colab](ai-service/docs/colab-deployment.md)
- [CI/CD](ai-service/docs/ci-cd.md)
