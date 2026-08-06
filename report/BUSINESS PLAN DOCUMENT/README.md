# 1Stream Business Plan Document

Source LaTeX của business plan đầy đủ, hợp nhất bốn phần:

- PA1 – Đội ngũ.
- PA2 – Sản phẩm.
- PA3 – Quảng bá và chiến lược tiếp cận thị trường.
- PA4 – Tài chính và gọi vốn.

Entry point là `main.tex`; bibliography dùng `biblatex` với backend Biber.

## Yêu cầu

- MiKTeX hoặc TeX Live bản đầy đủ/tương đối đầy đủ.
- XeLaTeX, Biber và `latexmk`.
- Các font `Times New Roman`, `Arial` và `Consolas` theo `businessplan_style.sty`.

Kiểm tra:

```powershell
xelatex --version
biber --version
latexmk --version
```

Trên Windows, ba font thường có sẵn. Trên Linux/macOS, cần cài font tương ứng hoặc chủ động đổi `\setmainfont`, `\setsansfont`, `\setmonofont` trong style rồi kiểm tra lại layout.

## Biên dịch khuyến nghị

Do tên thư mục có dấu cách, đặt đường dẫn trong dấu nháy:

```powershell
cd "report/BUSINESS PLAN DOCUMENT"
latexmk -xelatex -interaction=nonstopmode -halt-on-error main.tex
```

`latexmk` tự gọi XeLaTeX/Biber đủ số lần cần thiết và tạo bản PDF trong thư mục làm việc.

## Biên dịch thủ công

Nếu không dùng `latexmk`:

```powershell
xelatex -interaction=nonstopmode -halt-on-error main.tex
biber main
xelatex -interaction=nonstopmode -halt-on-error main.tex
xelatex -interaction=nonstopmode -halt-on-error main.tex
```

Lượt đầu tạo metadata bibliography; Biber sinh dữ liệu bibliography trung gian; hai lượt XeLaTeX sau cập nhật citation, mục lục, cross-reference và tổng số trang.

## Dọn file build

```powershell
latexmk -c
```

Lệnh giữ lại bản PDF và source. Muốn xóa cả PDF build bằng `latexmk -C`, hãy chắc chắn đã sao lưu bản cần giữ trước khi chạy.

## Cấu trúc

```text
main.tex                       Bìa, metadata, mục lục, include PA1–PA4
businessplan_style.sty         Font, palette, table/figure và bibliography style
refs.bib                       Cơ sở dữ liệu tài liệu tham khảo
PA1/                           Đội ngũ
PA2/                           Sản phẩm, khách hàng, MVP và đối thủ
PA3/                           Marketing và go-to-market
PA4/                           Tài chính và gọi vốn
appendix/financial_sources.tex Phụ lục nguồn số liệu tài chính
imgs/                          Ảnh chung, mockup, sơ đồ và logo
PA4/assets/                    Biểu đồ/bảng ảnh cho chương tài chính
```

Mỗi file `PA*/PA*.tex` là bộ điều phối chapter và `\input` các section nhỏ hơn. `main.tex` include bốn chapter, in bibliography rồi thêm phụ lục tài chính.

## Quy trình cập nhật

1. Chỉnh nội dung trong section thuộc PA tương ứng.
2. Nếu thêm section, thêm `\input{...}` vào file điều phối `PA*/PA*.tex`.
3. Đặt ảnh đúng thư mục đang được source tham chiếu; không đổi tên asset nếu chưa sửa mọi reference.
4. Thêm/chỉnh nguồn trong `refs.bib`, dùng citation key duy nhất và chạy lại Biber.
5. Cập nhật phụ lục nguồn tài chính khi số liệu hoặc ảnh bảng tính thay đổi.
6. Build bằng `latexmk`, sau đó kiểm tra trực quan toàn bộ PDF.

Checklist kiểm tra PDF:

- Không có citation `?`, reference `??` hoặc cảnh báo file ảnh bị thiếu.
- Mục lục, số chương/mục và tổng số trang đúng.
- Bảng không tràn lề; longtable lặp header đúng.
- Ảnh, caption và nguồn đọc được ở kích thước 100%.
- Link nội bộ/URL hoạt động.
- Không có trang trắng hoặc page break ngoài ý muốn.

## Bibliography

Style dùng `biblatex`/Biber, không dùng BibTeX trực tiếp. Sau khi sửa `refs.bib`, lệnh `latexmk -xelatex main.tex` là cách đơn giản nhất để cập nhật mọi citation.

Nếu bibliography không đổi:

```powershell
biber main
xelatex main.tex
xelatex main.tex
```

Kiểm tra thông báo của Biber và XeLaTeX trên console nếu citation key không được tìm thấy.

## Lỗi thường gặp

- `The font ... cannot be found`: cài font hoặc sửa font trong `businessplan_style.sty`; luôn build bằng XeLaTeX.
- `biber not found`: cài Biber cùng TeX distribution và mở terminal mới.
- Package LaTeX bị thiếu: bật auto-install của MiKTeX hoặc cài collection tương ứng trong TeX Live.
- `File ... not found`: build đang chạy sai working directory hoặc asset đã bị đổi tên.
- Citation vẫn là `?`: chạy đúng chuỗi XeLaTeX → Biber → XeLaTeX → XeLaTeX.
- Biber/MiKTeX lệch phiên bản: update toàn bộ TeX distribution thay vì chỉ một package.

## Bản PA4 độc lập

Nếu chỉ cần chương tài chính, dùng [`../PA4_1Stream_LaTeX/`](../PA4_1Stream_LaTeX/README.md). Bộ đó có entrypoint/style riêng và không chạy Biber.
