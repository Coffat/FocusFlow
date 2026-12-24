/**
 * Tạo Google Form khảo sát Vòng 1 (đo lại) theo google-form-uat.md.
 * Cách dùng: mở script.google.com bằng tài khoản sở hữu form, dán file này, chạy taoFormVong1.
 * Link chỉnh sửa in ở Nhật ký thực thi. Form cần được xem lại và bấm Xuất bản trước khi gửi.
 */
function taoFormVong1() {
  const form = FormApp.create('Đánh giá trải nghiệm sử dụng FocusFlow — Vòng 1 (đo lại)');
  form
    .setDescription(
      'Cảm ơn bạn đã tham gia thử nghiệm FocusFlow. Phiếu này mất khoảng 3 phút, không thu thập ' +
        'thông tin định danh. Câu trả lời chỉ dùng cho báo cáo môn học dưới dạng tổng hợp. ' +
        'Bạn có thể dừng bất cứ lúc nào.'
    )
    .setCollectEmail(false)
    .setLimitOneResponsePerUser(false)
    .setShuffleQuestions(false)
    .setProgressBar(true);

  form.addSectionHeaderItem().setTitle('Phần A — Thông tin phiên');
  form
    .addTextItem()
    .setTitle('Mã người tham gia')
    .setHelpText('Do người điều phối cung cấp, ví dụ P21.')
    .setRequired(true)
    .setValidation(
      FormApp.createTextValidation()
        .setHelpText('Nhập đúng dạng P21')
        .requireTextMatchesPattern('^P\\d{2}$')
        .build()
    );
  form
    .addMultipleChoiceItem()
    .setTitle('Bạn thuộc nhóm nào?')
    .setChoiceValues([
      'Sinh viên tự học / ôn thi (P1)',
      'Người đi làm học thêm kỹ năng (P2)',
      'Người ôn chứng chỉ / kỳ thi có hạn chót (P3)',
    ])
    .showOtherOption(true)
    .setRequired(true);
  form
    .addMultipleChoiceItem()
    .setTitle('Thiết bị bạn dùng trong phiên')
    .setChoiceValues(['Máy tính', 'Máy tính bảng', 'Điện thoại'])
    .setRequired(true);
  form
    .addCheckboxItem()
    .setTitle('Bạn đã từng dùng công cụ lập kế hoạch học tập/lịch nào trước đây?')
    .setChoiceValues([
      'Chưa dùng',
      'Google Calendar',
      'Notion',
      'Todoist / ứng dụng việc cần làm',
      'Trello',
    ])
    .showOtherOption(true)
    .setRequired(true);

  form
    .addPageBreakItem()
    .setTitle('Phần B — Thang đo SUS')
    .setHelpText(
      'Hãy chọn mức độ đồng ý với từng câu dựa trên toàn bộ trải nghiệm vừa rồi (không đánh giá ' +
        'riêng từng tính năng). 1 = Hoàn toàn không đồng ý, 5 = Hoàn toàn đồng ý.'
    );
  form
    .addGridItem()
    .setTitle('Mức độ đồng ý của bạn')
    .setRows([
      'Tôi nghĩ mình muốn sử dụng hệ thống này thường xuyên.',
      'Tôi thấy hệ thống phức tạp hơn mức cần thiết.',
      'Tôi thấy hệ thống dễ sử dụng.',
      'Tôi nghĩ mình cần sự hỗ trợ của người có chuyên môn kỹ thuật để sử dụng hệ thống.',
      'Tôi thấy các chức năng trong hệ thống phối hợp tốt với nhau.',
      'Tôi thấy hệ thống có quá nhiều điểm thiếu nhất quán.',
      'Tôi nghĩ hầu hết mọi người sẽ học cách sử dụng hệ thống rất nhanh.',
      'Tôi thấy hệ thống gây khó khăn khi sử dụng.',
      'Tôi cảm thấy rất tự tin khi sử dụng hệ thống.',
      'Tôi cần học nhiều thứ trước khi có thể bắt đầu sử dụng hệ thống.',
    ])
    .setColumns(['1 — Hoàn toàn không đồng ý', '2', '3', '4', '5 — Hoàn toàn đồng ý'])
    .setRequired(true);

  form
    .addPageBreakItem()
    .setTitle('Phần C — Ý kiến (không bắt buộc)')
    .setHelpText('Vui lòng không ghi tên, email hay thông tin cá nhân trong câu trả lời.');
  [
    'Điều bạn thấy hữu ích nhất ở FocusFlow là gì?',
    'Bước nào khiến bạn bối rối hoặc mất nhiều thời gian nhất?',
    'Nếu được sửa một điều, bạn sẽ sửa gì?',
  ].forEach((title) => form.addParagraphTextItem().setTitle(title).setRequired(false));

  Logger.log('Link chỉnh sửa: ' + form.getEditUrl());
  Logger.log('Link gửi người tham gia: ' + form.getPublishedUrl());
}
