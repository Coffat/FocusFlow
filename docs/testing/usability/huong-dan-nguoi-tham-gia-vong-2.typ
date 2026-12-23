// Hướng dẫn người tham gia UAT/SUS Vòng 2. Nguồn: protocol.md, tasks.md, consent.md, sus-vi.md, google-form-uat.md
// Dựng: typst compile <file>.typ
// Điền sẵn thông tin phiên (tùy chọn): --input ma=P11 --input lich="…" --input phong="…" --input phieu="…" --input lienhe="…"
#let green = rgb("#005234")
#let soft = rgb("#eef5f1")
#let line-c = rgb("#c3cec7")
#let grey = rgb("#55605a")
#set document(title: "Hướng dẫn người tham gia thử nghiệm FocusFlow, Vòng 2", author: "Nhóm FocusFlow")
#set page(paper: "a4", margin: (x: 2.1cm, top: 2cm, bottom: 1.9cm),
  footer: context [#set text(8.5pt, fill: grey)
    FocusFlow · Hướng dẫn người tham gia · Vòng 2 #h(1fr) #counter(page).display() / #counter(page).final().first()])
#set text(font: ("Helvetica Neue", "Arial"), size: 11.5pt, lang: "vi", hyphenate: false)
#set par(leading: 0.8em, spacing: 1.25em)
#set list(spacing: 0.95em, marker: text(fill: green)[•])
#set enum(spacing: 0.95em)
#show heading.where(level: 1): it => block(above: 1.7em, below: 0.9em, sticky: true, text(16pt, fill: green, weight: "bold", it.body))
#show heading.where(level: 2): it => block(above: 1.4em, below: 0.7em, sticky: true, text(12pt, weight: "bold", it.body))
#show link: it => text(fill: green, underline(it))
#let box-c = box(width: 9pt, height: 9pt, stroke: 0.8pt + green, radius: 1.5pt, baseline: 1pt)
#let check(body) = grid(columns: (15pt, 1fr), box-c, body)
#let note(body) = block(width: 100%, fill: soft, inset: 11pt, radius: 4pt, breakable: false, body)
#let field(k, label) = (text(fill: grey, label), if k in sys.inputs { strong(sys.inputs.at(k)) } else { box(width: 100%, height: 1em, stroke: (bottom: 0.6pt + line-c)) })
#let writing(n) = for _ in range(n) { block(height: 0.72cm, width: 100%, above: 0pt, below: 0pt, stroke: (bottom: 0.6pt + line-c)) }

#text(24pt, weight: "bold", fill: green)[Hướng dẫn tham gia\ thử nghiệm FocusFlow]
#v(-0.3em)
#text(12pt, fill: grey)[Đánh giá trải nghiệm người dùng, Vòng 2 · Dành cho người tham gia]

Cảm ơn bạn đã nhận lời. FocusFlow là ứng dụng web giúp người tự học lập lộ trình, xếp lịch và theo dõi việc học. Bạn sẽ dùng thử ứng dụng với một mục tiêu học của chính mình, rồi trả lời một phiếu đánh giá ngắn.

#note[*Chúng tôi đánh giá sản phẩm, không đánh giá bạn.* Nếu bạn lúng túng ở đâu, đó là thông tin quý để nhóm sửa sản phẩm. Hãy thao tác tự nhiên và nói thật, kể cả khi chê.]

== Thông tin phiên của bạn
#grid(columns: (4.6cm, 1fr), row-gutter: 13pt, align: bottom,
  ..field("ma", "Mã người tham gia"),
  ..field("lich", "Ngày và giờ"),
  ..field("phong", "Phòng họp trực tuyến"),
  ..field("phieu", "Link phiếu đánh giá"),
  ..field("lienhe", "Liên hệ người điều phối"),
  text(fill: grey)[Ứng dụng], link("https://focusflow.coftech.dev"),
)
#text(9pt, fill: grey)[Người điều phối gửi các thông tin này trước phiên. Mã có dạng P11, P12… và thay cho tên bạn trong mọi dữ liệu.]

== Phiên diễn ra thế nào
Cả phiên kéo dài khoảng 30–40 phút, làm trực tuyến cùng một người điều phối.
#table(columns: (2.6cm, 1fr), stroke: (x, y) => (bottom: 0.5pt + line-c), inset: (x: 4pt, y: 7pt),
  table.header(text(fill: grey)[Thời lượng], text(fill: grey)[Việc bạn làm]),
  [3 phút], [Đọc và xác nhận đồng ý tham gia],
  [25–30 phút], [Làm lần lượt 5 tác vụ, vừa làm vừa nói ra suy nghĩ],
  [5 phút], [Điền phiếu đánh giá SUS và 3 câu hỏi mở],
)

== Ai phù hợp để tham gia
- Bạn đang tự học hoặc ôn thi với một mục tiêu cụ thể, đủ 16 tuổi và quen dùng web.
- Bạn chưa tham gia Vòng 1, không thuộc nhóm phát triển và chưa được ai chỉ cách dùng FocusFlow. Nếu không đúng, hãy báo người điều phối trước phiên.

#pagebreak()
= 1. Quyền của bạn và việc đồng ý
Bạn tham gia tự nguyện, được bỏ qua câu hỏi hoặc dừng bất kỳ lúc nào mà không cần nêu lý do.

*Nhóm ghi lại:* thao tác, thời gian, lỗi gặp phải và câu trả lời của bạn, dưới mã ẩn danh. Nhóm cũng đọc một số chỉ số sử dụng của tài khoản thử, như thời điểm áp dụng lịch và số phiên học hoàn thành.

*Nhóm không thu:* mật khẩu, thông tin học tập nhạy cảm. Phiếu đánh giá không hỏi tên, email hay số điện thoại.

*Dữ liệu dùng để làm gì:* báo cáo môn học, ở dạng tổng hợp và ẩn danh. Bạn có thể yêu cầu rút dữ liệu theo mã của mình trước khi nhóm tổng hợp báo cáo.

#block(width: 100%, stroke: 0.8pt + line-c, inset: 13pt, radius: 4pt, breakable: false)[
  *Phiếu đồng ý*
  #check[Tôi đồng ý tham gia và cho phép dùng dữ liệu ẩn danh trong báo cáo.]
  #check[(Tùy chọn riêng) Tôi đồng ý ghi âm/màn hình để đối soát, được xóa sau đối soát.]
  #v(0.3em)
  #grid(columns: (1fr, 1fr), column-gutter: 1cm,
    [Mã: #box(width: 1fr, stroke: (bottom: 0.6pt + line-c))], [Ngày: #box(width: 1fr, stroke: (bottom: 0.6pt + line-c))])
]
Không đồng ý mục đầu thì phiên dừng và không có dữ liệu nào được thu. Không đồng ý mục thứ hai thì bạn vẫn tham gia bình thường.

= 2. Chuẩn bị trước phiên
#check[*Thiết bị* đã thống nhất với người điều phối: máy tính, máy tính bảng hoặc điện thoại. Dùng một thiết bị từ đầu đến cuối.]
#check[*Trình duyệt* đã cập nhật và mạng ổn định. Tắt thông báo cá nhân trước khi chia sẻ màn hình.]
#check[*Email thử* do người điều phối cấp. Nếu không được cấp, hãy dùng một email phụ mà bạn mở được ngay, vì ứng dụng gửi mã xác thực 6 số qua email. Báo người điều phối email bạn dùng.]
#check[*Mật khẩu mới* chỉ dùng cho lần thử này, không trùng mật khẩu bạn đang dùng ở nơi khác.]
#check[*Một mục tiêu học có thật:* bạn muốn học gì, đang ở trình độ nào, muốn xong khi nào, mỗi tuần rảnh khoảng bao nhiêu giờ.]
#check[*Khoảng 40 phút* yên tĩnh để nói thành tiếng.]

#note[*Đừng dùng thử hoặc xem hướng dẫn FocusFlow trước phiên.* Nhóm cần thấy lần đầu bạn gặp ứng dụng. Khi nhập mục tiêu, đừng ghi thông tin riêng tư, vì nội dung này được gửi tới dịch vụ AI để tạo lộ trình.]

#pagebreak()
= 3. Cách làm việc trong phiên
== Nói ra điều bạn đang nghĩ
Trong lúc làm, hãy nói thành tiếng bạn đang tìm gì, chờ đợi điều gì và có gì làm bạn bất ngờ. Ví dụ với một trang mua vé bất kỳ:
#note[“Tôi đang tìm chỗ đổi ngày… Tôi tưởng bấm vào đây sẽ ra lịch, nhưng nó lại quay về trang đầu… Chữ này tôi không hiểu lắm.”]

== Quy tắc chung
+ Người điều phối giao từng tác vụ. Bạn đọc xong yêu cầu, hỏi lại nếu câu chữ chưa rõ, rồi bắt đầu.
+ Bạn tự tìm cách làm. Người điều phối sẽ không chỉ nút bấm, dù bạn hỏi, để kết quả của mọi người so sánh được với nhau.
+ Khi thấy đã xong, hãy nói *“Tôi xong rồi”*. Khi không muốn thử tiếp, hãy nói *“Tôi muốn dừng tác vụ này”*. Cả hai đều là kết quả hợp lệ.
+ Mỗi tác vụ có mốc dừng. Hết giờ, người điều phối sẽ chuyển sang tác vụ sau. Bạn không cần vội.
+ Ngừng chia sẻ màn hình khi nhập mật khẩu, rồi chia sẻ lại.

== Khi gặp sự cố
#table(columns: (5cm, 1fr), stroke: (x, y) => (bottom: 0.5pt + line-c), inset: (x: 4pt, y: 8pt),
  table.header(text(fill: grey)[Tình huống], text(fill: grey)[Bạn nên làm]),
  [Ứng dụng đang xử lý], [Chờ bình thường. Bước dùng AI có thể mất vài chục giây. Hãy nói nếu bạn không rõ nó còn chạy hay không.],
  [Có thông báo lỗi], [Đọc to thông báo, rồi làm điều bạn sẽ làm nếu đang ở nhà một mình.],
  [Không nhận được mã email], [Xem thư mục thư rác. Vẫn không thấy thì báo người điều phối.],
  [Mất mạng, máy treo], [Báo người điều phối và vào lại phòng họp. Đừng tạo tài khoản mới khi chưa được nhắc.],
  [Bạn thấy mệt hoặc không thoải mái], [Nói ngay. Bạn có thể nghỉ hoặc kết thúc phiên.],
)

#pagebreak()
= 4. Năm tác vụ
Làm theo đúng thứ tự, trên cùng một tài khoản. Các tác vụ nối tiếp nhau, nên đừng xóa những gì vừa tạo.

#let task(code, mins, body, extra) = block(width: 100%, stroke: (left: 3pt + green), inset: (left: 13pt, y: 5pt), above: 1.7em, breakable: false)[
  #text(13pt, weight: "bold", fill: green)[#code] #h(1fr) #text(9.5pt, fill: grey)[Mốc dừng: #mins phút]
  #v(-0.3em)
  #text(12.5pt, weight: "medium", body)
  #v(-0.1em)
  #text(fill: grey, extra)
]
#task("T1", 6)[Tạo tài khoản thử và khai báo thời gian rảnh phù hợp tuần tới.][Đăng ký bằng email thử, không dùng nút Google. Khai báo giờ rảnh gần với tuần thật của bạn.]
#task("T2", 7)[Tạo một mục tiêu học của bạn và xem xét lộ trình đề xuất.][Dùng mục tiêu bạn đã chuẩn bị. Đọc như khi bạn sắp học theo nó thật, và cho biết bạn nghĩ bước tiếp theo là gì.]
#task("T3", 5)[Xem bản nháp lịch và quyết định áp dụng.][Hãy nói lịch này có hợp với bạn không và vì sao bạn quyết định như vậy.]
#task("T4", 6)[Bắt đầu một phiên học thử, kết thúc và ghi điều vừa học.][Bạn không cần học hết thời lượng. Học thử một hai phút rồi kết thúc, và viết điều bạn thật sự nhớ được.]
#task("T5", 6)[Bạn bận đột xuất: tạm dừng một lộ trình và xử lý kế hoạch tiếp theo.][Đây là tình huống giả định. Hãy hình dung vài ngày tới bạn không học được, rồi xử lý theo cách bạn thấy hợp lý.]

#v(1em)
#note[*Xong tác vụ cuối, hãy điền phiếu đánh giá ngay,* trước khi trao đổi với người điều phối về ứng dụng. Như vậy câu trả lời phản ánh đúng cảm nhận của riêng bạn.]

#pagebreak()
= 5. Phiếu đánh giá SUS
SUS là bảng hỏi 10 câu, thường dùng để đo mức dễ sử dụng của một hệ thống. Bạn điền trên link phiếu do người điều phối gửi. Bảng dưới đây để bạn xem trước cách trả lời, hoặc dùng thay khi không mở được link.

- Nhập đúng mã của bạn, rồi trả lời đủ 10 câu. Thiếu một câu thì cả phiếu không tính điểm được.
- Dựa trên *toàn bộ trải nghiệm* vừa rồi, không riêng một tính năng nào.
- *Đọc kỹ từng câu:* có câu khen, có câu chê, xen kẽ nhau. Với câu chê, chọn 5 nghĩa là bạn đồng ý với lời chê đó.
- Chọn theo cảm nhận đầu tiên. Nếu phân vân, chọn 3. Không có đáp án đúng.

#let o = circle(radius: 5pt, stroke: 0.8pt + green)
#let sus = (
  "Tôi nghĩ mình muốn sử dụng hệ thống này thường xuyên.",
  "Tôi thấy hệ thống phức tạp hơn mức cần thiết.",
  "Tôi thấy hệ thống dễ sử dụng.",
  "Tôi nghĩ mình cần sự hỗ trợ của người có chuyên môn kỹ thuật để sử dụng hệ thống.",
  "Tôi thấy các chức năng trong hệ thống phối hợp tốt với nhau.",
  "Tôi thấy hệ thống có quá nhiều điểm thiếu nhất quán.",
  "Tôi nghĩ hầu hết mọi người sẽ học cách sử dụng hệ thống rất nhanh.",
  "Tôi thấy hệ thống gây khó khăn khi sử dụng.",
  "Tôi cảm thấy rất tự tin khi sử dụng hệ thống.",
  "Tôi cần học nhiều thứ trước khi có thể bắt đầu sử dụng hệ thống.",
)
#text(9.5pt, fill: grey)[1 = Hoàn toàn không đồng ý · 2 = Không đồng ý · 3 = Trung lập · 4 = Đồng ý · 5 = Hoàn toàn đồng ý]
#table(columns: (0.8cm, 1fr, ..(0.95cm,) * 5), align: (x, y) => if x < 2 { left + horizon } else { center + horizon },
  stroke: (x, y) => (bottom: 0.5pt + line-c), inset: (x: 4pt, y: 8.5pt),
  table.header([], [], ..range(1, 6).map(n => strong(str(n)))),
  ..sus.enumerate().map(((i, q)) => (text(fill: grey, str(i + 1)), q, o, o, o, o, o)).flatten())

#pagebreak()
= 6. Ba câu hỏi mở
Không bắt buộc, nhưng rất hữu ích. Hãy nêu tình huống cụ thể bạn vừa gặp, và đừng ghi tên, email hay thông tin cá nhân.

*Điều bạn thấy hữu ích nhất ở FocusFlow là gì?*
#writing(3)
#v(0.6em)
*Bước nào khiến bạn bối rối hoặc mất nhiều thời gian nhất?*
#writing(3)
#v(0.6em)
*Nếu được sửa một điều, bạn sẽ sửa gì?*
#writing(3)

= 7. Sau phiên
#check[Kiểm tra phiếu đã gửi thành công. Nếu làm trên giấy, gửi ảnh chụp cho người điều phối.]
#check[Dừng chia sẻ màn hình và đăng xuất khỏi FocusFlow.]
#check[Giữ lại mã người tham gia, phòng khi bạn muốn rút dữ liệu.]
#check[Đừng kể chi tiết các tác vụ cho người sắp tham gia.]

*Nếu người điều phối mời bạn dùng tiếp vài ngày:* việc này không bắt buộc. Hãy dùng đúng tài khoản thử, học theo nhịp thật của bạn và cứ để lỡ buổi nếu bạn bận thật. Đừng bấm hoàn thành cho buổi bạn không học.

#v(0.8em)
#note[Cảm ơn bạn đã dành thời gian. Mỗi chỗ bạn chỉ ra hôm nay giúp FocusFlow dễ dùng hơn cho những người tự học khác.]
