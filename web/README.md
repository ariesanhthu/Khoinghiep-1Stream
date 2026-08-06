# 1Stream Web

Frontend prototype cho 1Stream Education Studio, mô phỏng quy trình chuẩn bị nội dung và điều khiển một phiên livestream tư vấn tuyển sinh. Ứng dụng dùng React 19, TypeScript, Vite, React Router, Zustand, Tailwind CSS và Radix UI.

## Phạm vi chức năng

- Landing page và màn hình đăng nhập demo.
- Dashboard, gói dịch vụ và quota video.
- Thư viện khóa học, giọng nói và người mẫu/video.
- Luồng mô phỏng kết nối TikTok, Facebook và YouTube.
- Thiết lập phiên live theo bốn bước.
- Live preview, chat/lead giả lập, AI auto-reply và màn hình điều khiển live.
- Dữ liệu mẫu CSV/FAQ trong `public/samples/`.

> Frontend hiện không gọi `ai-service`. Tất cả thao tác nghiệp vụ là mô phỏng trong trình duyệt và được lưu bằng Zustand `persist`/`localStorage`.

## Yêu cầu

- Node.js `^20.19.0` hoặc `>=22.12.0` (yêu cầu của Vite 8 trong lockfile).
- npm đi kèm Node.js.

Kiểm tra phiên bản:

```powershell
node --version
npm --version
```

## Cài đặt và chạy development

Từ thư mục gốc repository:

```powershell
cd web
npm install
npm run dev
```

Mở <http://localhost:5173>.

Form đăng nhập là demo. Nhập tên hoặc email bất kỳ rồi submit; password hiện không được kiểm tra hoặc gửi tới server. Sau khi đăng nhập, ứng dụng chuyển đến `/live/preview`.

### Đổi cổng development

PowerShell:

```powershell
$env:WEB_V2_PORT=5174
npm run dev
```

Bash/zsh:

```bash
WEB_V2_PORT=5174 npm run dev
```

## Các lệnh npm

| Lệnh | Mục đích |
| --- | --- |
| `npm run dev` | Chạy Vite dev server có HMR |
| `npm run typecheck` | Kiểm tra TypeScript, không tạo output |
| `npm run lint` | Chạy ESLint trên project |
| `npm run build` | Type-check project references và tạo production bundle |
| `npm run preview` | Phục vụ production bundle để kiểm tra cục bộ |

Build production:

```powershell
npm run typecheck
npm run lint
npm run build
npm run preview
```

Vite preview mặc định mở ở <http://localhost:4173>. Khi deploy, host phải hỗ trợ SPA fallback về `index.html` cho các route như `/live/preview` hoặc `/products`.

## Lưu ý về lockfile

Ở trạng thái hiện tại, `npm ci` có thể dừng vì `package-lock.json` thiếu các dependency gián tiếp `@emnapi/core` và `@emnapi/runtime`. `npm install` vẫn là lệnh bootstrap phù hợp. Để khôi phục clean install cho CI:

1. Chạy `npm install` bằng đúng phiên bản Node/npm mà nhóm thống nhất.
2. Review thay đổi trong `package-lock.json`.
3. Chạy lại typecheck, lint và build.
4. Commit `package.json` và `package-lock.json` cùng nhau.

## Luồng sử dụng demo

1. Vào `/login` và đăng nhập bằng chuỗi bất kỳ.
2. Vào `/platforms`, chọn một nền tảng và duyệt màn hình cấp quyền mô phỏng.
3. Kiểm tra hoặc chỉnh dữ liệu ở `/products`, `/voices` và `/models`.
4. Vào `/live/setup`, chọn nền tảng, khóa học, giọng và người mẫu.
5. Bắt đầu phiên để vào `/live/dashboard`, hoặc dùng `/live/preview` cho bản preview tương tác.

Các kết nối nền tảng không thực hiện OAuth thật và các bình luận live được sinh bằng timer/dữ liệu mẫu.

## Route chính

| Route | Nội dung |
| --- | --- |
| `/` | Landing page |
| `/login` | Đăng nhập demo |
| `/connect/:platform/callback` | Màn hình cấp quyền nền tảng mô phỏng |
| `/dashboard` | Tổng quan workspace |
| `/subscription` | Gói dịch vụ và quota |
| `/products` | Thư viện khóa học |
| `/voices` | Thư viện giọng nói |
| `/models` | Thư viện người mẫu/video |
| `/platforms` | Kết nối nền tảng |
| `/live/setup` | Wizard cấu hình live |
| `/live/dashboard` | Điều khiển phiên live mô phỏng |
| `/live/preview` | Preview và copilot demo |

Các route ứng dụng được bảo vệ bằng trạng thái `isAuthenticated` trong client. Đây không phải cơ chế xác thực production.

## Dữ liệu và reset demo

Zustand lưu dữ liệu dưới các key:

- `1stream.auth`
- `1stream.live`
- `1stream.models.education`
- `1stream.platforms`
- `1stream.products.education`
- `1stream.subscription`
- `1stream.voices`

Để đưa demo về dữ liệu seed ban đầu, xóa Site Data/Local Storage của `localhost:5173` trong DevTools rồi tải lại trang. Thao tác này chỉ xóa dữ liệu demo trên trình duyệt hiện tại.

## Cấu trúc source

```text
src/
  components/common/    Thành phần dùng lại theo nghiệp vụ
  components/layout/    Public, app và live-preview layout
  components/ui/        UI primitives dựa trên Radix
  lib/seed.ts            Dữ liệu demo ban đầu
  pages/public/          Landing, login và callback mô phỏng
  pages/app/             Dashboard, thư viện và live workflow
  routes/                Router và protected route phía client
  store/                 Zustand stores có localStorage persistence
  types/                 Kiểu dữ liệu dùng chung
public/                  Ảnh, video và file CSV mẫu
```

Alias `@` trỏ tới `src/` và được khai báo trong `vite.config.ts`/TypeScript config.

## Tích hợp backend sau này

Backend chạy độc lập trong `../ai-service`. Khi nối hai phần:

- cấu hình `AI_API_CORS_ORIGINS=http://localhost:5173`;
- không đưa `AI_API_API_KEY_SECRET` hoặc provider key trực tiếp vào bundle frontend;
- đặt một backend/BFF có xác thực người dùng để gọi AI API;
- thay OAuth nền tảng, comment stream, file upload và session demo bằng API thật;
- bổ sung loading, retry, error mapping và kiểm tra quota từ server.

Xem [README gốc](../README.md) và [API reference](../ai-service/docs/api-reference.md) để chạy backend.
