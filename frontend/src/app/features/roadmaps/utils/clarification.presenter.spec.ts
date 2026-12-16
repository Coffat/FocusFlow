import { describe, expect, it } from 'vitest';
import { presentClarification } from './clarification.presenter';

describe('Tóm tắt bối cảnh', () => {
  it('chỉ hiển thị nội dung dành cho người học khi bối cảnh còn thiếu', () => {
    const context = JSON.stringify({
      schema_version: 2, status: 'PARTIAL', session_id: 'private-id', synthesized_text: '',
      answers: [
        { question_text: 'Trình độ?', answer: 'Mới bắt đầu', question_id: 'internal' },
        { question_text: 'Thời gian?', free_text: '5 giờ' },
        { question_text: 'Câu bỏ qua', answer: null },
      ],
      facts: [{ evidence: ['private-id'] }],
    });
    const result = presentClarification(context);
    expect(result.answers).toEqual([
      { question: 'Trình độ?', answer: 'Mới bắt đầu' },
      { question: 'Thời gian?', answer: '5 giờ' },
    ]);
    expect(result.label).toBe('Đã ghi nhận một phần');
    expect(JSON.stringify(result)).not.toContain('private-id');
  });

  it('giữ tóm tắt cũ và nội dung tổng hợp', () => {
    expect(presentClarification('Đã học cơ bản.').summary).toBe('Đã học cơ bản.');
    expect(presentClarification('{"synthesized_text":"Học buổi tối"}').summary).toBe('Học buổi tối');
    expect(presentClarification('{"status":"SKIPPED"}').label).toBe('Đã bỏ qua phỏng vấn');
  });

  it('không in dữ liệu kỹ thuật khi JSON thiếu hoặc bị lỗi', () => {
    for (const value of ['{"session_id":', '[]', '{"answers":[null,1],"schema_version":2}', null]) {
      expect(presentClarification(value).summary).toBe('');
      expect(presentClarification(value).answers).toEqual([]);
    }
  });
});
