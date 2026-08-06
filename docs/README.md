# 1Stream Facebook Multi-Page Livestream — Documentation

Bộ tài liệu triển khai MVP cho phép 1Stream kết nối nhiều Facebook Page và phát đồng thời lên ít nhất hai Page.

## Tài liệu

1. [`01-facebook-multistream-requirements.md`](./01-facebook-multistream-requirements.md)  
   Yêu cầu nghiệp vụ, yêu cầu chức năng/phi chức năng, acceptance criteria và release criteria.

2. [`02-facebook-multistream-technical-spec.md`](./02-facebook-multistream-technical-spec.md)  
   Kiến trúc, data model, API, state machine, FFmpeg, security và testing specification.

3. [`03-facebook-multistream-installation-guide.md`](./03-facebook-multistream-installation-guide.md)  
   Hướng dẫn áp dụng code, cấu hình Meta App, Docker/Python/Frontend, kiểm thử và xử lý lỗi.

## Phạm vi

- Facebook Page, không hỗ trợ hồ sơ cá nhân.
- Tối thiểu hai Page khác nhau cho mỗi phiên phát.
- SQLite + local FFmpeg process cho MVP.
- Production cần authentication workspace, PostgreSQL, secret manager và worker supervisor.
