# 1Stream — Yêu cầu hệ thống Facebook Multi-Page Livestream

| Thuộc tính | Giá trị |
|---|---|
| Tài liệu | Business & Software Requirements Specification |
| Hệ thống | 1Stream |
| Phân hệ | Facebook Multi-Page Livestream |
| Phiên bản | MVP 1.0 |
| Trạng thái | Sẵn sàng triển khai kỹ thuật |
| Phạm vi nền tảng | Facebook Page |

## 1. Bối cảnh

1Stream đã có giao diện web và các dịch vụ AI tạo nội dung. Tuy nhiên, luồng kết nối nền tảng hiện tại chưa hỗ trợ quản lý nhiều Facebook Page như các kênh độc lập và chưa có cơ chế phát đồng thời một nguồn video tới ít nhất hai Page.

Phân hệ này bổ sung khả năng:

- đăng nhập Facebook qua OAuth;
- lấy các Page mà người dùng có quyền quản lý;
- lưu mỗi Page thành một kênh riêng;
- chọn tối thiểu hai Page;
- tạo Facebook Live cho từng Page;
- dùng FFmpeg phân phối cùng một nguồn video đến nhiều đầu ra;
- theo dõi và dừng toàn bộ phiên phát.

## 2. Mục tiêu nghiệp vụ

### 2.1 Mục tiêu chính

Cho phép một người vận hành 1Stream kết nối và phát đồng thời lên **ít nhất hai Facebook Page** trong một thao tác, không phải cấu hình thủ công từng đầu ra livestream.

### 2.2 Chỉ số thành công MVP

- Hệ thống lưu được tối thiểu hai Facebook Page trong cùng một workspace.
- Hai Page có thể đến từ cùng một hoặc nhiều tài khoản Facebook quản trị khác nhau.
- Người dùng không thể bắt đầu phiên phát khi chọn dưới hai Page.
- Mỗi Page được tạo một Facebook Live Video riêng.
- Một tiến trình phát có thể phân phối video đến từ hai đầu ra Facebook trở lên.
- Khi dừng phiên, FFmpeg và các Facebook Live Video liên quan đều được kết thúc hoặc báo rõ lỗi từng đầu ra.
- Access token không xuất hiện trên frontend, URL, log hoặc response công khai.

## 3. Tác nhân

| Tác nhân | Mô tả |
|---|---|
| Quản trị viên workspace | Kết nối/ngắt Facebook Page, cấu hình và bắt đầu/dừng phiên live. |
| Người vận hành livestream | Chọn Page, nguồn video, tiêu đề, theo dõi trạng thái phiên. |
| Facebook OAuth/Graph API | Xác thực, cung cấp Page, tạo và kết thúc Live Video. |
| Facebook Gateway | Backend quản lý OAuth, token, Page, live session và FFmpeg. |
| FFmpeg | Đọc một nguồn video và phân phối tới nhiều URL phát. |
| 1Stream AI Service | Tạo nội dung video; không trực tiếp quản lý Facebook token. |

## 4. Phạm vi

### 4.1 Trong phạm vi MVP

- Kết nối Facebook bằng OAuth.
- Kết nối nhiều lần để lấy Page từ nhiều tài khoản quản trị.
- Quản lý danh sách Facebook Page theo workspace.
- Mỗi Page là một `channel` độc lập.
- Chọn từ 2 đến 10 Page cho một phiên phát.
- Nhận nguồn video dạng URL mà FFmpeg đọc được.
- Tạo một Live Video trên mỗi Page.
- Phát đồng thời bằng FFmpeg tee output.
- Hiển thị trạng thái session và từng destination.
- Dừng toàn bộ phiên phát.
- Mã hóa Page access token tại backend.
- SQLite cho MVP.

### 4.2 Ngoài phạm vi MVP

- Phát trực tiếp lên hồ sơ Facebook cá nhân.
- Livestream TikTok/YouTube trong cùng phiên.
- Lập lịch phát.
- Bình luận realtime và AI auto-reply production.
- Thanh toán theo số phút phát.
- High availability, multi-region, autoscaling.
- Retry riêng một destination mà không khởi động lại pipeline.
- Dashboard phân tích viewer/reaction nâng cao.

## 5. Giả định và phụ thuộc

- Meta App đã được tạo và cấu hình đúng redirect URI.
- App có các quyền đã được Meta phê duyệt cần thiết cho việc đọc Page và tạo Live Video.
- Người dùng có quyền phù hợp trên Page.
- Máy chạy gateway có thể truy cập Internet và Meta Graph API.
- Máy chạy FFmpeg có thể truy cập `source_url`.
- Nguồn video có codec/format FFmpeg hỗ trợ.
- Frontend và gateway được cấu hình CORS đúng domain.
- Phiên bản Graph API và danh sách scope phải được xác nhận theo tài liệu Meta tại thời điểm triển khai; không cố định trong source code.

## 6. User stories

### US-01 — Kết nối Facebook

Là quản trị viên workspace, tôi muốn đăng nhập Facebook để 1Stream lấy các Page tôi được phép quản lý.

### US-02 — Kết nối thêm tài khoản

Là quản trị viên workspace, tôi muốn thực hiện OAuth lần nữa bằng tài khoản Facebook khác để bổ sung thêm Page mà không ghi đè Page đã kết nối.

### US-03 — Quản lý Page

Là người vận hành, tôi muốn xem tên, ID và trạng thái của từng Page để biết Page nào sẵn sàng phát.

### US-04 — Ngắt Page

Là quản trị viên, tôi muốn ngắt một Page khỏi workspace mà không ảnh hưởng Page khác.

### US-05 — Chọn nhiều Page

Là người vận hành, tôi muốn chọn tối thiểu hai Page để phát cùng một nội dung.

### US-06 — Bắt đầu livestream

Là người vận hành, tôi muốn nhập URL nguồn, tiêu đề và mô tả rồi bắt đầu phát đồng thời.

### US-07 — Theo dõi trạng thái

Là người vận hành, tôi muốn thấy trạng thái từng Page để nhận biết đầu ra nào đang phát hoặc lỗi.

### US-08 — Dừng livestream

Là người vận hành, tôi muốn dừng toàn bộ phiên phát bằng một thao tác.

## 7. Yêu cầu chức năng

### FR-01 — Khởi tạo OAuth

- Backend phải cung cấp endpoint tạo Facebook authorization URL.
- Request phải chứa `workspace_id`.
- Backend phải tạo OAuth `state` được ký và có thời hạn.
- Frontend chỉ chuyển hướng đến URL do backend trả về.

### FR-02 — Xử lý OAuth callback

- Backend phải xác thực `state` trước khi xử lý authorization code.
- Backend phải đổi code thành user token theo luồng được Facebook hỗ trợ.
- Backend phải lấy danh sách Page và Page token tương ứng.
- Backend không được trả token về frontend.
- Sau xử lý, backend chuyển hướng về `/facebook/channels` với kết quả thành công hoặc lỗi.

### FR-03 — Lưu nhiều Facebook Page

- Mỗi Page phải được lưu thành một `FacebookChannel` riêng.
- Khóa duy nhất phải là `(workspace_id, facebook_page_id)`.
- Kết nối lại cùng Page phải cập nhật token và metadata thay vì tạo bản ghi trùng.
- Page từ lần OAuth mới không được làm mất các Page đã tồn tại.

### FR-04 — Mã hóa token

- Page access token phải được mã hóa trước khi lưu cơ sở dữ liệu.
- Chỉ gateway được phép giải mã token.
- Không log token hoặc URL phát bí mật.

### FR-05 — Liệt kê kênh

- Người dùng phải xem được các Page thuộc workspace hiện tại.
- Response phải gồm `channel_id`, `facebook_page_id`, `page_name`, ảnh đại diện, trạng thái và thời gian cập nhật.
- Response không chứa token.

### FR-06 — Ngắt kênh

- Người dùng có thể ngắt một Page bằng `channel_id`.
- Hệ thống phải kiểm tra Page thuộc đúng workspace.
- Thao tác không được ảnh hưởng Page khác.

### FR-07 — Chọn Page

- Frontend chỉ cho phép Page trạng thái `ready` được chọn.
- Nút bắt đầu phải bị khóa khi chọn dưới hai Page.
- Backend phải validate lại, không tin hoàn toàn dữ liệu frontend.
- Danh sách Page trong một request phải khác nhau.

### FR-08 — Tạo live session

- Request phải chứa:
  - `workspace_id`;
  - từ 2 đến 10 `channel_ids`;
  - `source_url` hợp lệ;
  - `title` không rỗng;
  - `description` tùy chọn.
- Backend phải tạo session trạng thái `preparing` trước khi gọi Facebook.
- Mỗi Page phải có một destination riêng.

### FR-09 — Tạo Facebook Live Video

- Backend phải gọi Graph API tạo Live Video cho từng Page.
- Mỗi destination phải lưu `live_video_id`.
- Không khởi chạy FFmpeg khi có dưới hai stream URL hợp lệ.

### FR-10 — Phân phối video

- Hệ thống phải dùng một tiến trình FFmpeg để đọc `source_url`.
- Hệ thống phải phát tới ít nhất hai output.
- Lỗi một output trong quá trình phát không được làm FFmpeg dừng ngay nếu các output khác vẫn hoạt động và cấu hình `onfail=ignore` có hiệu lực.

### FR-11 — Theo dõi session

- Hệ thống phải cung cấp endpoint lấy trạng thái session.
- Response phải hiển thị trạng thái tổng và trạng thái từng destination.
- Lỗi phải gắn đúng Page/destination.

### FR-12 — Dừng session

- API stop phải có tính idempotent.
- Hệ thống phải terminate FFmpeg trước.
- Hệ thống phải yêu cầu kết thúc từng Facebook Live Video.
- Session chuyển `stopped` khi tất cả destination dừng thành công.
- Session chuyển `partial_failure` nếu có destination không kết thúc được.

### FR-13 — Phản hồi lỗi

- Lỗi validate trả `422`.
- Không tìm thấy channel/session trả `404`.
- Channel không sẵn sàng trả `409`.
- Lỗi từ Facebook hoặc FFmpeg khi khởi tạo trả nhóm lỗi gateway phù hợp, hiện tại là `502`.
- Message lỗi không được chứa token hoặc stream URL.

### FR-14 — Điều hướng frontend

Frontend phải có tối thiểu hai màn hình:

- `/facebook/channels`: kết nối và quản lý Facebook Page.
- `/facebook/multistream`: chọn Page, cấu hình nguồn và điều khiển phiên live.

## 8. Quy tắc nghiệp vụ

| ID | Quy tắc |
|---|---|
| BR-01 | Một Facebook Page chỉ tồn tại một lần trong một workspace. |
| BR-02 | Một Page có thể được kết nối lại để cập nhật token. |
| BR-03 | Một phiên live phải có ít nhất hai Page khác nhau. |
| BR-04 | Chỉ channel trạng thái `ready` được dùng để phát. |
| BR-05 | Mỗi Page tương ứng một Live Video và một destination. |
| BR-06 | Không chạy FFmpeg khi chưa có ít nhất hai output hợp lệ. |
| BR-07 | `workspace_id` từ query/body MVP phải được thay bằng workspace lấy từ phiên đăng nhập ở production. |
| BR-08 | Token và stream URL là dữ liệu bí mật, không hiển thị cho người dùng. |
| BR-09 | Dừng lại một session đã dừng phải trả trạng thái hiện tại, không tạo lỗi mới. |
| BR-10 | Phiên bản Graph API và scope là cấu hình môi trường bắt buộc. |

## 9. Yêu cầu phi chức năng

### NFR-01 — Bảo mật

- Secret chỉ tồn tại ở backend.
- Token lưu bằng mã hóa đối xứng chuẩn, khóa nằm ngoài source code.
- OAuth callback production dùng HTTPS.
- OAuth state phải chống sửa đổi và hết hạn.
- CORS chỉ cho phép domain đã cấu hình.
- Không commit `.env`.
- Không log request/response nguyên bản từ Graph API nếu chứa token hoặc stream URL.

### NFR-02 — Hiệu năng

- API liệt kê Page mục tiêu phản hồi dưới 2 giây trong điều kiện bình thường, không tính độ trễ mạng ngoài hệ thống.
- Thao tác tạo session phải trả kết quả sau khi Facebook destinations và FFmpeg đã khởi động; không giữ request vô hạn.
- MVP hỗ trợ tối đa 10 Page trong một request.

### NFR-03 — Tin cậy

- Dữ liệu Page và session phải được lưu bền vững qua restart container.
- Database phải được mount ra volume.
- Stop API phải idempotent.
- Không được tạo FFmpeg process trùng cho cùng một `session_id`.

### NFR-04 — Khả năng bảo trì

- Facebook integration phải tách khỏi AI generation service.
- OAuth, security, persistence, Graph API client và FFmpeg manager phải là các module riêng.
- Cấu hình phải lấy từ biến môi trường.
- API và model phải có type validation.

### NFR-05 — Quan sát hệ thống

MVP tối thiểu phải log:

- OAuth callback thành công/thất bại, không chứa token;
- session ID khi bắt đầu/dừng;
- Page/destination bị lỗi;
- exit code và stderr đã lọc của FFmpeg;
- lỗi Graph API đã chuẩn hóa.

Production nên bổ sung metrics:

- số channel ready/error;
- số session đang phát;
- thời gian chuẩn bị session;
- số lỗi theo destination;
- số FFmpeg process và exit code.

### NFR-06 — Khả năng mở rộng

- MVP dùng SQLite và process trong memory.
- Production phải có hướng chuyển sang PostgreSQL, secret manager và worker/process supervisor mà không đổi API công khai.

## 10. Mô hình trạng thái

### 10.1 Channel

- `ready`
- `permission_error`
- `token_expired`
- `disconnected`

### 10.2 Session

- `preparing`
- `streaming`
- `partial_failure`
- `failed`
- `stopping`
- `stopped`

### 10.3 Destination

- `creating`
- `ready`
- `streaming`
- `failed`
- `stopped`

## 11. Acceptance criteria

### AC-01 — Kết nối hai Page

**Given** workspace chưa có Facebook Page  
**When** người dùng hoàn thành OAuth và có quyền trên Page A, sau đó OAuth bằng tài khoản khác có Page B  
**Then** danh sách channel có cả A và B, không ghi đè lẫn nhau và không trả token về trình duyệt.

### AC-02 — Chặn dưới hai Page

**Given** chỉ một Page được chọn  
**When** người dùng nhấn bắt đầu hoặc gọi API  
**Then** frontend khóa nút và backend trả lỗi validation nếu request vẫn được gửi.

### AC-03 — Bắt đầu phát

**Given** có hai Page `ready` và một nguồn video hợp lệ  
**When** tạo live session  
**Then** mỗi Page có một `live_video_id`, FFmpeg có ít nhất hai output và session chuyển `streaming`.

### AC-04 — Lỗi một Page khi chuẩn bị

**Given** một trong các Page không thể tạo Live Video  
**When** tạo session  
**Then** FFmpeg không được chạy nếu còn dưới hai output hợp lệ, session chuyển `failed`, destination lỗi có message đã chuẩn hóa.

### AC-05 — Dừng phiên

**Given** session đang `streaming`  
**When** người dùng dừng  
**Then** FFmpeg bị kết thúc, từng Facebook Live Video được dừng và trạng thái cuối là `stopped` hoặc `partial_failure`.

### AC-06 — Stop idempotent

**Given** session đã `stopped`  
**When** gọi stop lần nữa  
**Then** API trả session hiện tại, không tạo thêm process hoặc lỗi không cần thiết.

### AC-07 — Tách workspace

**Given** channel thuộc workspace A  
**When** workspace B cố dùng hoặc ngắt channel đó  
**Then** hệ thống từ chối và không tiết lộ thông tin channel.

## 12. Tiêu chí hoàn thành MVP

- Hoàn thành code gateway, frontend và cấu hình Docker.
- Có tài liệu Requirement, Technical Spec và Installation Guide.
- Chạy được `python -m compileall` cho gateway.
- Frontend chạy typecheck/build thành công sau khi áp dụng code vào repository.
- Health check trả `{"status":"ok"}`.
- Kết nối thực tế được ít nhất hai Facebook Page thử nghiệm.
- Thực hiện được start/stop với hai destination.
- Không có token trong frontend network response hoặc log.
- Có test bằng tay theo checklist release.

## 13. Rủi ro

| Rủi ro | Ảnh hưởng | Giảm thiểu |
|---|---|---|
| Meta thay đổi phiên bản API/quyền | OAuth hoặc tạo live thất bại | Giữ version/scope ở env; xác nhận tài liệu trước release. |
| App chưa qua App Review | Chỉ tài khoản thuộc app có thể thử | Test bằng app role trước; chuẩn bị review sớm. |
| Token hết hạn/thu hồi | Channel không phát được | Chuẩn hóa trạng thái token và cho phép kết nối lại. |
| Nguồn video không truy cập được | FFmpeg không khởi động | Kiểm tra URL, network và codec trước khi live. |
| SQLite/process memory | Không phù hợp nhiều instance | Chỉ dùng MVP; chuyển PostgreSQL + worker ở production. |
| FFmpeg restart làm gián đoạn mọi Page | Mất đồng thời các output | Production tách worker và bổ sung retry theo destination. |
