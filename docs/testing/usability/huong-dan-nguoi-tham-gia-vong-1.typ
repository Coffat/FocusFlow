// Hướng dẫn thao tác FocusFlow cho người dùng thử Vòng 1 (đo lại). Ảnh chụp từ app thật, nằm ở huong-dan-anh/.
// Dựng 10 bản P21–P30 vào huong-dan-vong-1-do-lai/: bash tao-10-ban-huong-dan-vong-1.sh
// Bản chung không gắn mã: typst compile huong-dan-nguoi-tham-gia-vong-1.typ
#let ma = sys.inputs.at("ma", default: none)
#let phieu = sys.inputs.at("phieu", default: none)
#let ma-text = if ma == none [mã được cấp (ví dụ P21)] else [mã *#ma*]
#let green = rgb("#005234")
#let soft = rgb("#eef5f1")
#let line-c = rgb("#c3cec7")
#let grey = rgb("#55605a")
#set document(title: "Hướng dẫn sử dụng FocusFlow" + if ma != none { " - " + ma }, author: "Nhóm FocusFlow")
#set page(paper: "a4", margin: (x: 2cm, top: 1.8cm, bottom: 1.8cm),
  footer: context [#set text(8.5pt, fill: grey)
    Hướng dẫn sử dụng FocusFlow #if ma != none [· Mã người tham gia #ma] #h(1fr) #counter(page).display() / #counter(page).final().first()])
#set text(font: ("Helvetica Neue", "Arial"), size: 11pt, lang: "vi", hyphenate: false)
#set par(leading: 0.75em, spacing: 1.1em)
#set list(spacing: 0.8em, marker: text(fill: green)[•])
#set enum(spacing: 0.85em, numbering: n => text(fill: green, weight: "bold")[#n.])
#show heading.where(level: 1): it => block(above: 0pt, below: 0.9em, sticky: true, text(18pt, fill: green, weight: "bold", it.body))
#show heading.where(level: 2): it => block(above: 1.5em, below: 0.8em, sticky: true, text(12.5pt, weight: "bold", it.body))
#show link: it => text(fill: green, underline(it))
#let nut(body) = box(fill: soft, inset: (x: 4pt), outset: (y: 3pt), radius: 3pt, text(fill: green, weight: "bold", body))
#let note(body) = block(width: 100%, fill: soft, inset: 10pt, radius: 4pt, breakable: false, body)
#let xong(body) = note[*Xong khi:* #body]
// cat: (trái, trên, phải, dưới) theo pixel màn hình 1280×800
#let anh(file, cap, w: 12cm, cat: (0, 0, 1280, 800)) = {
  let (x0, y0, x1, y1) = cat
  let k = w / (x1 - x0)
  block(width: 100%, breakable: false, above: 1.1em, below: 1.2em, align(center)[
    #box(width: w, height: (y1 - y0) * k, stroke: 0.6pt + line-c, radius: 5pt, clip: true,
      place(top + left, dx: -x0 * k, dy: -y0 * k, image("huong-dan-anh/" + file, width: 1280 * k, height: 800 * k)))
    #v(-0.4em)
    #text(9pt, fill: grey, cap)
  ])
}

#text(25pt, weight: "bold", fill: green)[Hướng dẫn sử dụng FocusFlow]
#v(-0.4em)
#text(12pt, fill: grey)[Dùng thử khoảng 10 phút, sau đó trả lời khảo sát 3 phút]

FocusFlow giúp bạn biến một mục tiêu học thành lộ trình và lịch học vừa với giờ rảnh của mình. Hãy làm lần lượt 6 phần dưới đây, trên cùng một tài khoản và một thiết bị.

#if ma != none {
  block(width: 100%, stroke: 1.2pt + green, radius: 5pt, inset: 12pt, grid(columns: (auto, 1fr), column-gutter: 16pt, align: horizon,
    text(26pt, fill: green, weight: "bold", ma),
    [*Đây là mã người tham gia của bạn.* Bạn dùng mã này ở 2 chỗ: ô “Họ và tên” khi đăng ký, và câu đầu tiên của phiếu khảo sát. Đừng đổi mã hoặc đưa bản này cho người khác.]))
}

#table(columns: (1.6cm, 1fr, 2.4cm), stroke: (x, y) => (bottom: 0.5pt + line-c), inset: (x: 4pt, y: 7.5pt),
  table.header(text(fill: grey)[Phần], text(fill: grey)[Bạn sẽ làm], text(fill: grey)[Khoảng]),
  [1], [Tạo tài khoản], [2 phút],
  [2], [Khai báo thời gian rảnh], [1 phút],
  [3], [Tạo mục tiêu, để AI lập lộ trình và lịch, rồi áp dụng], [4 phút],
  [4], [Học thử một phiên và ghi lại điều vừa học], [2 phút],
  [5], [Tạm dừng lộ trình khi bận, rồi tiếp tục], [1 phút],
  [6], [Trả lời khảo sát], [3 phút],
)

== Trước khi bắt đầu
- Mở trình duyệt và vào #link("https://focusflow.coftech.dev").
- Chuẩn bị một email mở được ngay để nhận mã xác thực, và một mật khẩu mới từ 8 ký tự.
- Nghĩ sẵn một mục tiêu học có thật: học gì, đang ở trình độ nào, muốn xong khi nào.
- Khi nhập mục tiêu và ghi chú, đừng ghi thông tin riêng tư, vì nội dung được gửi tới dịch vụ AI.

#note[*Dùng điện thoại?* Các bước giống nhau. Riêng thanh menu nằm sau nút ba gạch ở góc trên bên phải. Ảnh trong tài liệu chụp trên máy tính với dữ liệu mẫu, nên nội dung của bạn sẽ khác.]

#pagebreak()
= Phần 1. Tạo tài khoản
+ Vào #link("https://focusflow.coftech.dev/sign-up"). Ở ô *Họ và tên*, nhập #ma-text thay cho tên thật. Điền email và mật khẩu hai lần.
+ Đánh dấu hai ô bắt buộc: đồng ý điều khoản và xác nhận đủ 16 tuổi. Ô thứ ba là tùy chọn.
+ Bấm #nut[Tiếp tục xác thực OTP].
#let w-dk = 7.8cm
#let k = w-dk / 544 // pixel màn hình → cm, khớp cat bên dưới
#block(breakable: false, width: 100%, align(center, box(width: w-dk)[
  #anh("dangky-P11.jpg", "Biểu mẫu đăng ký", w: w-dk, cat: (362, 0, 906, 712))
  #place(top + left, dx: (448 - 362) * k, dy: 84 * k,
    box(width: 300 * k, height: 26 * k, fill: white, align(left + horizon, text(16 * k, if ma == none [P21] else [#ma]))))
]))
4. Mở email, lấy mã 6 số và nhập vào màn hình xác thực. Mã có hiệu lực 5 phút. Không thấy email thì xem thư mục thư rác, hoặc gửi lại sau 1 phút.
+ Bấm #nut[Xác nhận & Tiếp tục].
#anh("02.jpg", "Màn hình nhập mã xác thực", w: 8cm, cat: (362, 205, 906, 625))
#xong[bạn thấy trang *Tổng quan* với dòng “Chưa có lộ trình học”.]

#pagebreak()
= Phần 2. Khai báo thời gian rảnh
FocusFlow chỉ xếp lịch vào giờ bạn khai báo ở đây, nên hãy nhập gần với tuần thật của bạn.
+ Bấm vào mã của bạn ở góc trên bên phải, chọn #nut[Thời gian rảnh]. Trên điện thoại, bấm nút ba gạch rồi chọn #nut[Thời gian rảnh].
#anh("04.jpg", "Mục Thời gian rảnh trong menu tài khoản", w: 12.5cm, cat: (620, 10, 1240, 335))
2. Chọn một *Mẫu lịch nhanh* gần với bạn nhất, ví dụ “Sinh viên đại học”.
+ Nếu cần, chỉnh từng ngày: kéo thanh trượt để đổi số giờ, chọn buổi Sáng, Chiều hay Tối, tắt công tắc ở ngày bạn nghỉ.
+ Bấm #nut[Lưu lịch rảnh].
#anh("06.jpg", "Lịch rảnh sau khi lưu", w: 14.5cm, cat: (20, 90, 1270, 800))
#xong[hiện dòng “Đã lưu cấu hình thời gian rảnh thành công!”.]

#pagebreak()
= Phần 3. Tạo mục tiêu và lịch học
== Bước 1: Nhập mục tiêu
+ Vào #nut[Lộ trình] trên thanh menu, bấm #nut[Tạo lộ trình].
+ Viết mục tiêu càng cụ thể càng tốt, ví dụ “Ôn TOEIC Reading từ 550 lên 650 điểm trong 4 tuần”.
+ Chọn trình độ hiện tại, số giờ học mỗi tuần và ngày muốn hoàn thành.
+ Bấm #nut[Tiếp tục: AI Phỏng vấn Làm rõ].
#anh("08.jpg", "Bước 1, nhập mục tiêu", w: 13cm, cat: (112, 56, 1156, 745))
#pagebreak()
== Bước 2: Trả lời câu hỏi của AI
+ Chọn đáp án hợp với bạn ở từng câu. Có thể ghi thêm ý riêng.
+ Bấm #nut[Gửi câu trả lời] và chờ AI tạo cột mốc. Thường mất vài chục giây, đừng đóng trang.
#anh("09.jpg", "Bước 2, trả lời câu hỏi làm rõ", w: 13cm, cat: (112, 56, 1156, 745))

== Bước 3: Duyệt cột mốc
+ Đọc các cột mốc. Bạn có thể sửa tên, đổi số giờ, xóa hoặc thêm cột mốc.
+ Bấm #nut[Phê duyệt Cột mốc Cấp 1 & Xếp lịch] và chờ hệ thống xếp lịch.
#anh("11.jpg", "Bước 3, xem và chỉnh cột mốc", w: 13.5cm, cat: (112, 56, 1156, 745))
#pagebreak()
== Bước 4: Xem bản nháp và áp dụng
+ Xem các buổi học được đề xuất. Đổi cách xem bằng #nut[Cây lộ trình], #nut[Danh sách] hoặc #nut[Lịch Tuần].
+ Nếu có cảnh báo màu cam, hãy đọc rồi đánh dấu ô xác nhận nếu bạn đồng ý.
+ Bấm #nut[Áp dụng vào Lịch chính thức]. Trước khi bấm nút này, lịch vẫn chỉ là bản nháp.
#anh("13.jpg", "Bước 4, bản nháp lịch học", w: 13.5cm, cat: (112, 56, 1156, 745))
#xong[mở #nut[Thời khóa biểu] và thấy các buổi học của bạn.]

#pagebreak()
= Phần 4. Học thử một phiên
+ Bấm #nut[Vào học] ở góc trên bên phải.
+ Kiểm tra nhiệm vụ đang chọn, rồi bấm #nut[Bắt đầu]. Đồng hồ sẽ chạy.
#anh("18.jpg", "Phiên học đang chạy", w: 11.5cm, cat: (0, 0, 1280, 750))
3. Học thử khoảng 1 phút, sau đó bấm #nut[Dừng sớm]. Nếu học hết giờ, bấm #nut[Hoàn tất].
+ Đánh dấu ô xác nhận kết thúc sớm. Nếu đã làm xong nhiệm vụ thì đánh dấu cả nhiệm vụ đó.
+ Ở ô *Ghi chú rút ra*, viết điều bạn nhớ được, ít nhất 30 ký tự và 6 từ khác nhau.
+ Chọn mức tự tin, độ khó, mức tập trung, rồi bấm #nut[Xác nhận hoàn tất].
#anh("19.jpg", "Ghi lại điều vừa học khi kết thúc phiên", w: 7.4cm, cat: (376, 38, 904, 760))
#xong[hộp thoại đóng lại và phiên học được ghi nhận.]

#pagebreak()
= Phần 5. Tạm dừng khi bận
Giả sử tuần tới bạn bận đột xuất. Thay vì để lỡ bài, bạn tạm dừng lộ trình và FocusFlow tự lùi các buổi học.
+ Vào #nut[Lộ trình] và mở lộ trình của bạn.
+ Bấm nút ba chấm ở góc trên bên phải, chọn #nut[Tạm dừng lộ trình].
#anh("21.jpg", "Tạm dừng từ trang chi tiết lộ trình", w: 13.5cm, cat: (20, 20, 1260, 470))
3. Chọn ngày bắt đầu và ngày kết thúc. Lý do có thể bỏ trống.
+ Bấm #nut[Xác nhận tạm dừng]. Nếu được hỏi về việc học thêm tối đa 30 phút cuối ngày, hãy đọc rồi đánh dấu nếu bạn đồng ý.
#anh("22.jpg", "Chọn khoảng thời gian tạm dừng", w: 11cm, cat: (360, 185, 910, 612))
Sau bước này, nhãn cạnh tên lộ trình đổi thành “Tạm dừng” và các buổi học lùi sang sau ngày kết thúc. Nếu hiện thông báo lịch mới trễ hạn chót, bạn chỉ cần đọc rồi đóng lại.
5. Giờ hãy thử học lại sớm: bấm nút ba chấm, chọn #nut[Tiếp tục lộ trình], rồi #nut[Xác nhận tiếp tục lộ trình].
#xong[nhãn cạnh tên lộ trình trở lại “Đang học”.]

#pagebreak()
= Phần 6. Trả lời khảo sát
+ Mở phiếu khảo sát: #if phieu != none [#link(phieu)[bấm vào đây để mở phiếu]. Nếu không bấm được, dùng link nhóm đã gửi.] else [dùng link nhóm đã gửi cho bạn.]
+ Ở câu “Mã người tham gia”, nhập #ma-text. Phiếu không hỏi tên hay email.
+ Trả lời đủ 10 câu đánh giá, từ 1 (hoàn toàn không đồng ý) đến 5 (hoàn toàn đồng ý). Đọc kỹ từng câu, vì có câu khen và câu chê xen kẽ.
+ Ở 3 câu cuối, hãy ghi phần nào bạn thích, phần nào khó hoặc *không làm được*, và điều bạn muốn sửa. Sau đó bấm #nut[Gửi].

Hãy trả lời ngay sau khi dùng xong, theo đúng cảm nhận của bạn. Không có đáp án đúng hay sai, và góp ý thẳng thắn giúp nhóm nhiều nhất.

== Gặp trục trặc?
#table(columns: (5.4cm, 1fr), stroke: (x, y) => (bottom: 0.5pt + line-c), inset: (x: 4pt, y: 8pt),
  [Không nhận được mã email], [Kiểm tra thư rác, chờ 1 phút rồi gửi lại mã. Kiểm tra bạn gõ đúng email.],
  [AI chạy lâu hoặc báo lỗi], [Chờ thêm khoảng một phút. Nếu có nút #nut[Thử lại] thì bấm nút đó.],
  [Không bấm được nút Áp dụng], [Kéo lên xem có cảnh báo nào cần đánh dấu xác nhận không.],
  [Không bấm được Bắt đầu], [Kiểm tra bạn đã áp dụng lịch và đã chọn một nhiệm vụ.],
  [Nút Xác nhận hoàn tất bị mờ], [Ghi chú còn quá ngắn, hoặc bạn chưa đánh dấu ô kết thúc sớm.],
  [Không tạm dừng được], [Kết thúc phiên học đang chạy trước, rồi thử lại.],
)

Vẫn chưa được thì chụp màn hình và gửi cho người đã mời bạn. Cảm ơn bạn đã dùng thử FocusFlow!
