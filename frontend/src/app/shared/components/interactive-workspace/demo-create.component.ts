import { ChangeDetectionStrategy, Component, inject, output } from '@angular/core';
import { LucideAngularModule } from 'lucide-angular';
import { DemoSession } from './demo-session';

@Component({
  selector: 'ff-demo-create',
  imports: [LucideAngularModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrls: ['./demo.scss'],
  styles: [`
    .canvas { background:linear-gradient(145deg,var(--wash),var(--base) 70%); }
    .form { display:grid; gap:17px; max-width:580px; margin:12px auto; }
    label,b { display:block; font-weight:600; }
    input { width:100%; margin-top:7px; padding:13px; background:var(--paper); border:1px solid var(--line); border-radius:12px; font-size:16px; }
    .question { padding:18px; border-radius:16px; background:var(--paper); box-shadow:0 3px 12px var(--shadow); }
    .question b { color:var(--purple); margin-bottom:6px; }
    .segment { margin-top:12px; flex-wrap:wrap; }
    .segment button { white-space:normal; }
    .steps { display:grid; gap:13px; }
    .steps li { display:flex; align-items:center; gap:12px; animation:arrive .35s backwards; }
    .steps span { color:var(--green); background:var(--wash); padding:10px; border-radius:13px; }
    .steps small { margin-left:auto; white-space:nowrap; }
    @media(max-width:500px) { .question { padding:12px; } .segment button { padding:8px 4px; } }
  `],
  template: `
    <div class="scene">
      <div class="canvas">
        <div class="form">
          <div class="eyebrow">01 · Mục tiêu và năng lực</div>
          <h3>Bạn muốn học gì?</h3>
          <label>Tên mục tiêu
            <input #goal maxlength="60" [value]="s.goal()" (input)="s.goal.set(goal.value); ready.set(false)" />
          </label>
          <div class="question">
            <b><lucide-icon class="inline-block align-middle mr-1" name="sparkles" [size]="17" /> AI hỏi thêm</b>
            <p>Bạn đã từng viết API bằng Python chưa?</p>
            <div class="segment">
              <button [attr.aria-pressed]="!s.foundation()" (click)="choose(false)">Mới bắt đầu</button>
              <button [attr.aria-pressed]="s.foundation()" (click)="choose(true)">Đã viết API</button>
            </div>
          </div>
          <div class="flex gap-3 items-center">
            <lucide-icon name="calendar-days" [size]="22" />
            <div><b>Giờ rảnh trong tuần</b><p>Thứ 2 – Thứ 6 · 19:00 – 21:30</p></div>
          </div>
          <small>Kịch bản học Backend mẫu · Chỉ đổi tên và trình độ trong demo.</small>
        </div>
      </div>
      <aside class="detail">
        <div class="eyebrow">02 · {{ ready() ? 'Duyệt cột mốc' : 'Đề xuất từ AI' }}</div>
        <h4>{{ ready() ? 'Khung lộ trình' : '5 cột mốc học tập' }}</h4>
        <p aria-live="polite">{{ s.foundation() ? 'Ôn nhanh HTTP, sau đó tập trung vào SQL và thiết kế API.' : 'Bắt đầu với bài thực hành gửi yêu cầu HTTP trước khi học SQL và API.' }}</p>
        <ol class="steps">
          @for (item of s.lessons; track item.title; let i = $index) {
            <li [style.animation-delay.ms]="i * 100">
              <span><lucide-icon [name]="item.icon" [size]="17" /></span>
              <b>{{ item.title }}</b><small>{{ item.minutes }} phút</small>
            </li>
          }
        </ol>
        @if (ready()) {
          <button class="primary mt-auto" (click)="next.emit()">Duyệt và xem lộ trình <lucide-icon name="arrow-right" [size]="16" /></button>
        } @else {
          <button class="primary mt-auto" [disabled]="!s.goal().trim()" (click)="ready.set(true)">
            <lucide-icon name="sparkles" [size]="16" /> Tạo khung lộ trình
          </button>
        }
      </aside>
    </div>
  `,
})
export class DemoCreateComponent {
  readonly s = inject(DemoSession);
  readonly ready = this.s.approved;
  readonly next = output<void>();

  choose(value: boolean): void {
    this.s.foundation.set(value);
    this.ready.set(false);
  }
}
