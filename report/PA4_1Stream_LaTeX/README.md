# PA4 – Tài chính và Gọi vốn – 1Stream

Bản LaTeX độc lập cho Chương 4 của business plan, gồm 15 mục tài chính/gọi vốn, phụ lục nguồn dữ liệu và các biểu đồ/bảng ảnh đi kèm.

## Yêu cầu

- MiKTeX hoặc TeX Live bản tương đối đầy đủ.
- XeLaTeX.
- Font `DejaVu Serif` và `DejaVu Sans` đã cài trên hệ điều hành.
- `latexmk` được khuyến nghị để tự chạy đủ số lượt biên dịch.

Kiểm tra:

```powershell
xelatex --version
latexmk --version
```

## Biên dịch

Chạy từ đúng thư mục này để các đường dẫn `sections/`, `assets/` và `appendix/` hoạt động:

```powershell
cd "report/PA4_1Stream_LaTeX"
latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex
```

Kết quả chính là bản PDF được tạo trong thư mục làm việc.

Nếu không có `latexmk`, chạy XeLaTeX hai lần để cập nhật mục lục và tham chiếu:

```powershell
xelatex -interaction=nonstopmode -halt-on-error main.tex
xelatex -interaction=nonstopmode -halt-on-error main.tex
```

## Dọn file phụ trợ

Giữ lại PDF và xóa các artifact trung gian do `latexmk` biết:

```powershell
latexmk -c
```

Lệnh này không xóa `main.tex`, source trong `sections/`, ảnh trong `assets/` hoặc bản PDF kết quả.

## Cấu trúc

```text
main.tex                         Entry point, bìa, mục lục và phụ lục
chapter_4.tex                    Thứ tự 15 mục của Chương 4
sections/                        Nội dung 4.01–4.15
appendix/financial_sources.tex   Nguồn dữ liệu và vị trí kiểm chứng
assets/                          Biểu đồ và ảnh chụp bảng tính
businessplan_style.sty           Font, màu, bảng, heading/header/footer
```

Một số asset chính:

- `figure_revenue_ebit_user.png`: doanh thu và EBIT do nhóm cung cấp.
- `figure_use_of_funds_user.png`: kế hoạch sử dụng vốn do nhóm cung cấp.
- `breakeven.png`: biểu đồ hòa vốn; năm 2030 được ghi riêng là năm tài chính đầu tiên EBIT dương.
- `customer_growth.png` và các file `sheet_*.png`: tăng trưởng khách hàng và ảnh bảng tính nguồn.

## Chỉnh sửa nội dung

1. Chỉnh mục tương ứng trong `sections/` thay vì dồn nội dung vào `main.tex`.
2. Nếu thêm/bớt mục, cập nhật thứ tự `\input{...}` trong `chapter_4.tex`.
3. Thêm ảnh vào `assets/` và dùng đường dẫn tương đối từ entrypoint.
4. Cập nhật `appendix/financial_sources.tex` khi thay số liệu hoặc nguồn kiểm chứng.
5. Biên dịch lại và kiểm tra toàn bộ PDF, đặc biệt bảng rộng, page break, mục lục, chú thích hình và số trang.

## Lỗi thường gặp

- `fontspec` hoặc lỗi font: xác nhận đang dùng XeLaTeX, không dùng `pdflatex`, và cài đủ DejaVu Serif/Sans.
- Thiếu package LaTeX: dùng package manager của MiKTeX hoặc cài collection tương ứng trong TeX Live.
- Không tìm thấy ảnh/section: terminal đang đứng sai thư mục; chạy lệnh từ `report/PA4_1Stream_LaTeX`.
- Mục lục hoặc số trang cũ: chạy thêm một lượt XeLaTeX hoặc dùng `latexmk`.
- MiKTeX hỏi cài package lần đầu: cho phép cài package thiếu rồi chạy lại build.

## Liên quan

Bản business plan đầy đủ PA1–PA4 nằm tại [`../BUSINESS PLAN DOCUMENT/`](../BUSINESS%20PLAN%20DOCUMENT/README.md). Hai bộ có style/đường dẫn riêng; luôn build từ entrypoint của bộ đang chỉnh.
