function field(value: unknown, key: string): unknown {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return undefined;
  return (value as Record<string, unknown>)[key];
}

function readable(value: unknown): string {
  if (typeof value !== 'string') return '';
  const text = value.trim();
  return text.startsWith('{') || text.startsWith('[') ? '' : text;
}

// The API stores legacy prose and versioned interview data in the same string field.
export function presentClarification(raw: string | null | undefined) {
  const text = raw?.trim() ?? '';
  let data: unknown;
  if (text.startsWith('{') || text.startsWith('[')) {
    try {
      data = JSON.parse(text);
    } catch {
      // A truncated interview must never be displayed as legacy prose.
      data = null;
    }
  }
  const status = field(data, 'status');
  const items = field(data, 'answers');
  const answers = Array.isArray(items) ? items.flatMap((item: unknown) => {
    const question = readable(field(item, 'question_text'));
    const answer = readable(field(item, 'answer')) || readable(field(item, 'free_text'));
    return question && answer ? [{ question, answer }] : [];
  }) : [];
  const summary = readable(field(data, 'synthesized_text')) || readable(text);
  const label = status === 'SKIPPED' ? 'Đã bỏ qua phỏng vấn'
    : status === 'PARTIAL' ? 'Đã ghi nhận một phần'
    : summary || answers.length ? 'Đã ghi nhận thông tin' : 'Chưa có tóm tắt';
  return { label, summary, answers };
}
