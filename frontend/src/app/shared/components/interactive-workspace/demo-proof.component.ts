import { ChangeDetectionStrategy, Component, output, signal } from '@angular/core';

@Component({
  selector: 'ff-demo-proof',
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrls: ['./demo.scss'],
  styles: [`
    .canvas { display:flex; flex-direction:column; gap:18px; }
    .questions { display:flex; gap:8px; }
    .questions button { background:var(--paper); border:1px solid var(--line); }
    .questions [aria-pressed=true] { background:var(--green); color:var(--on-primary); }
    textarea { width:100%; border:1px solid var(--line); border-radius:14px; padding:15px; background:var(--paper); resize:vertical; }
    input { width:100%; accent-color:var(--green); }
    .example { padding:16px; border-radius:14px; background:var(--wash); color:var(--green); }
    .score { color:var(--green); font-size:40px; letter-spacing:-.04em; }
    .missing { color:var(--amber); }
    @media(max-width:430px) { .questions button { padding:9px 12px; } }
  `],
  template: `
    <div class="scene">
      <div class="canvas">
        <div class="eyebrow">Kiểm chứng hiểu sâu · Kiến trúc sạch</div>
        <h3>Thử giải thích bằng lời của bạn</h3>
        <div class="questions">
          @for (item of questions; track item.prompt; let i = $index) {
            <button [attr.aria-pressed]="i === index()" (click)="index.set(i)">Câu {{ i + 1 }}</button>
          }
        </div>
        <label class="font-semibold" for="demo-answer">{{ questions[index()].prompt }}</label>
        <textarea id="demo-answer" #answer rows="4" placeholder="Viết câu trả lời của bạn…"
          [value]="answers()[index()]" (input)="update(answer.value)"></textarea>
        <small>{{ answers()[index()].trim().length }}/15 ký tự tối thiểu · Tự đối chiếu với đáp án mẫu</small>
        <label>Mức tự tin của bạn · {{ confidence() }}%
          <input type="range" #level [value]="confidence()" (input)="confidence.set(+level.value)" />
        </label>
      </div>
      <aside class="detail">
        <div class="eyebrow">Bài làm mẫu · 3 câu</div>
        <h4>Đánh giá theo từng ý</h4>
        <div><b class="score">80</b> / 100 điểm</div>
        <div class="example" aria-live="polite">
          <b>Ý cần có · Câu {{ index() + 1 }}</b>
          <div class="mt-2">{{ questions[index()].key }}</div>
        </div>
        <p><b class="missing">Gợi ý ôn tập</b><br/>{{ questions[index()].hint }}</p>
        <small>Điểm minh họa của bài mẫu. Demo không gửi câu trả lời đi chấm.</small>
        <button class="primary mt-auto" (click)="next.emit()">Xem đánh giá tuần và tháng</button>
      </aside>
    </div>
  `,
})
export class DemoProofComponent {
  readonly next = output<void>();
  readonly index = signal(0);
  readonly confidence = signal(75);
  readonly answers = signal(['', '', '']);
  readonly questions = [
    { prompt: 'Vì sao phần nghiệp vụ không nên phụ thuộc vào cơ sở dữ liệu?', key: 'Có thể thay cách lưu trữ mà vẫn giữ nguyên quy tắc nghiệp vụ.', hint: 'Thử thay PostgreSQL bằng bộ nhớ khi viết kiểm thử.' },
    { prompt: 'Cổng giao tiếp đóng vai trò gì?', key: 'Cổng mô tả thao tác nghiệp vụ cần dùng, độc lập với cách triển khai.', hint: 'Viết giao diện tìm bài học theo mã.' },
    { prompt: 'Bộ chuyển đổi kết nối với cổng như thế nào?', key: 'Bộ chuyển đổi triển khai cổng và chuyển đổi dữ liệu của hệ thống bên ngoài.', hint: 'Phân biệt dữ liệu trả về từ SQL và đối tượng nghiệp vụ.' },
  ];

  update(answer: string): void {
    this.answers.update(items => items.map((value, i) => i === this.index() ? answer : value));
  }
}
