import pptxgen from "pptxgenjs";
import fs from "node:fs";
import path from "node:path";

const pptx = new pptxgen();
pptx.defineLayout({ name: "HIVEK_WIDE", width: 16, height: 9 });
pptx.layout = "HIVEK_WIDE";
pptx.author = "1Stream";
pptx.subject = "Remake slide 06 - Ba trụ cột sản phẩm";
pptx.title = "1Stream - Ba trụ cột sản phẩm";
pptx.company = "1Stream";
pptx.lang = "vi-VN";
pptx.theme = {
  headFontFace: "Arial",
  bodyFontFace: "Arial",
  lang: "vi-VN",
};

const C = {
  bg: "F4F8FD",
  white: "FFFFFF",
  navy: "0B1F3A",
  muted: "627B9A",
  line: "D9E7F7",
  blue: "2C67C7",
  blueSoft: "EAF2FF",
  teal: "31B2BC",
  tealSoft: "E9F9FA",
  amber: "F8B400",
  amberSoft: "FFF6D9",
};

function addText(slide, text, x, y, w, h, opts = {}) {
  slide.addText(text, {
    x, y, w, h,
    fontFace: "Arial",
    fontSize: 12,
    color: C.navy,
    margin: 0,
    breakLine: false,
    fit: "shrink",
    valign: "mid",
    ...opts,
  });
}

function rounded(slide, x, y, w, h, fill, line = fill, radius = 0.1) {
  slide.addShape(pptx.ShapeType.roundRect, {
    x, y, w, h,
    rectRadius: radius,
    fill: { color: fill },
    line: { color: line, width: 1 },
  });
}

function addPillar(slide, cfg) {
  const { x, accent, soft, no, title, desc, proofLabel, proof, bullets } = cfg;
  const w = 4.6;

  rounded(slide, x, 2.57, w, 3.57, C.white, C.line);
  slide.addShape(pptx.ShapeType.rect, {
    x, y: 2.57, w: 0.08, h: 3.57,
    fill: { color: accent }, line: { color: accent, transparency: 100 },
  });
  rounded(slide, x + 0.28, 2.27, 0.64, 0.58, accent, accent);
  addText(slide, no, x + 0.28, 2.27, 0.64, 0.58, {
    bold: true, fontSize: 15, color: C.white, align: "center",
  });
  addText(slide, title, x + 1.1, 2.31, 3.18, 0.38, {
    bold: true, fontSize: 15.5,
  });
  addText(slide, desc, x + 0.38, 3.03, 3.82, 0.66, {
    fontSize: 11.5, color: "28415F", valign: "top", breakLine: true,
  });

  bullets.forEach((item, i) => {
    slide.addShape(pptx.ShapeType.ellipse, {
      x: x + 0.4, y: 3.91 + i * 0.43, w: 0.12, h: 0.12,
      fill: { color: accent }, line: { color: accent },
    });
    addText(slide, item, x + 0.64, 3.82 + i * 0.43, 3.48, 0.3, {
      fontSize: 10.6, color: "304965",
    });
  });

  addText(slide, proofLabel.toUpperCase(), x + 0.38, 5.27, 1.1, 0.22, {
    bold: true, fontSize: 8.5, color: accent, charSpacing: 0.8,
  });
  rounded(slide, x + 0.38, 5.54, 3.82, 0.42, soft, soft);
  addText(slide, proof, x + 0.58, 5.54, 3.42, 0.42, {
    bold: true, fontSize: 9.6, color: C.navy, align: "center",
  });
}

const slide = pptx.addSlide();
slide.background = { color: C.bg };

// Header and brand
slide.addShape(pptx.ShapeType.rect, {
  x: 0, y: 0, w: 16, h: 0.98,
  fill: { color: C.white }, line: { color: C.white, transparency: 100 },
});
const logoPath = path.resolve("report/BUSINESS PLAN DOCUMENT/imgs/logo_doithu/logo_1stream.png");
if (fs.existsSync(logoPath)) {
  slide.addImage({ path: logoPath, x: 0.28, y: 0.12, w: 0.62, h: 0.62, transparency: 0 });
}
addText(slide, "1Stream", 0.93, 0.2, 1.22, 0.38, { bold: true, fontSize: 18 });

rounded(slide, 2.48, 0.17, 13.08, 0.62, C.white, C.line);
const nav = ["VẤN ĐỀ", "THỊ TRƯỜNG", "GIẢI PHÁP", "KINH DOANH", "TIẾP CẬN", "TÀI CHÍNH", "ĐỘI NGŨ"];
const navW = 1.78;
nav.forEach((item, i) => {
  const x = 2.76 + i * 1.8;
  if (i === 2) rounded(slide, x - 0.08, 0.22, navW, 0.52, C.blue, C.blue);
  addText(slide, item, x, 0.27, navW - 0.16, 0.32, {
    bold: true, fontSize: 9.5, align: "center", color: i === 2 ? C.white : C.navy,
  });
});

// Narrative title
addText(slide, "BA TRỤ CỘT, MỘT LUỒNG VẬN HÀNH", 0.64, 1.22, 8.4, 0.45, {
  bold: true, fontSize: 24,
});
addText(slide,
  "Từ dữ liệu khóa học đã duyệt đến video, tương tác và báo cáo — luôn có điểm kiểm soát của con người.",
  0.64, 1.72, 11.4, 0.38,
  { fontSize: 12.5, color: C.muted }
);
rounded(slide, 12.38, 1.35, 2.98, 0.48, C.navy, C.navy);
addText(slide, "SERVICE-ENABLED SOFTWARE", 12.55, 1.35, 2.64, 0.48, {
  bold: true, fontSize: 9.5, color: C.white, align: "center", charSpacing: 0.4,
});

addPillar(slide, {
  x: 0.64, accent: C.blue, soft: C.blueSoft, no: "01", title: "AI LIVE VIDEO",
  desc: "Biến dữ liệu khóa học đã xác nhận thành nội dung livestream có thể duyệt và tái sử dụng.",
  bullets: ["Kịch bản từ dữ liệu đã duyệt", "Voice hoặc avatar, video nền, phụ đề", "Bản xem trước và lịch sử chỉnh sửa"],
  proofLabel: "Đầu ra", proof: "Video đã duyệt · số lượt sửa rõ ràng",
});
addPillar(slide, {
  x: 5.7, accent: C.teal, soft: C.tealSoft, no: "02", title: "AI SALES / LEAD AGENT",
  desc: "Phản hồi câu hỏi lặp lại, ghi nhận nhu cầu và chuyển đúng trường hợp cho đội tư vấn.",
  bullets: ["FAQ dựa trên knowledge base", "Ghi nhận nhu cầu và thông tin lead", "Handover khi ngoài phạm vi dữ liệu"],
  proofLabel: "Nguyên tắc", proof: "Không tự suy đoán ngoài dữ liệu",
});
addPillar(slide, {
  x: 10.76, accent: C.amber, soft: C.amberSoft, no: "03", title: "LIVESTREAM OPERATIONS",
  desc: "Điều phối lịch phát, giờ-kênh, trạng thái kỹ thuật và báo cáo sau mỗi phiên.",
  bullets: ["Lịch phát và tài khoản đủ điều kiện", "Theo dõi trạng thái, cảnh báo gián đoạn", "Tổng hợp giờ-kênh, FAQ, lead và lỗi"],
  proofLabel: "Đo lường", proof: "Tỷ lệ phát thành công · lead · lỗi",
});

// Operating model and differentiator
rounded(slide, 0.64, 6.48, 14.72, 0.73, "E7F0FC", "E7F0FC");
rounded(slide, 0.64, 6.48, 3.15, 0.73, C.navy, C.navy);
addText(slide, "VẬN HÀNH CÓ KIỂM SOÁT", 0.9, 6.48, 2.64, 0.73, {
  bold: true, fontSize: 11, color: C.white, align: "center",
});
addText(slide,
  "Giai đoạn đầu, đội ngũ 1Stream kiểm tra dữ liệu, duyệt nội dung, cấu hình phiên và giám sát ngoại lệ; chỉ tự phục vụ khi quy trình đã ổn định.",
  4.06, 6.56, 10.93, 0.56,
  { bold: true, fontSize: 10.3, align: "center", color: "254260" }
);

rounded(slide, 1.74, 7.53, 12.52, 0.58, C.blue, C.blue);
addText(slide, "KHÁC BIỆT: một đầu mối chịu trách nhiệm cho video, giờ-kênh, FAQ, lead và báo cáo.",
  2.08, 7.53, 11.84, 0.58,
  { bold: true, fontSize: 12.2, color: C.white, align: "center" }
);
slide.addShape(pptx.ShapeType.chevron, {
  x: 14.05, y: 7.48, w: 0.72, h: 0.68,
  fill: { color: C.amber }, line: { color: C.amber, transparency: 100 },
});

slide.addNotes(`Nguồn nội dung: 1Stream Business Plan Document, Chương 2 - Mô tả sản phẩm, Các tính năng chính và Mô hình hoạt động cơ bản.\nSlide được làm lại từ slide 6 của 1Stream_Pitch_Deck_HIVEK_Template.pptx.pdf.`);

const outDir = path.resolve("output");
fs.mkdirSync(outDir, { recursive: true });
await pptx.writeFile({ fileName: path.join(outDir, "1Stream_Slide_06_Remake.pptx") });

