import { ChangeDetectionStrategy, Component, inject, output } from '@angular/core';
import { LucideAngularModule } from 'lucide-angular';
import { DemoSession } from './demo-session';

@Component({
  selector: 'ff-demo-study',
  imports: [LucideAngularModule],
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrls: ['./demo.scss', './demo-study.component.scss'],
  template: `
    <div class="scene">
      <div class="canvas flex flex-col items-center justify-center gap-5">
        @if (s.completed()) {
          <div class="success"><lucide-icon name="check" [size]="42" /></div>
          <h3 role="status">Đã hoàn thành bài học</h3>
          <p>Tiến độ lộ trình · {{ s.progress() }}%</p>
          <progress [value]="s.progress()" max="100" aria-label="Tiến độ lộ trình"></progress>
          <button class="primary" (click)="next.emit()">Kiểm tra kiến thức</button>
          <button (click)="s.reset()">Thử lại phiên mẫu</button>
        } @else {
          <div class="segment">
            @for (minutes of [25,15]; track minutes) {
              <button [attr.aria-pressed]="s.duration() === minutes" [disabled]="s.running() || s.reviewing()"
                (click)="s.reset(minutes)">{{ minutes === 25 ? 'Pomodoro' : 'Phiên nhanh' }} · {{ minutes }} phút</button>
            }
          </div>
          <div class="dial">
            <svg viewBox="0 0 240 240" aria-hidden="true">
              <circle cx="120" cy="120" r="113" />
              <circle cx="120" cy="120" r="113" pathLength="1" stroke-dasharray="1"
                [attr.stroke-dashoffset]="1 - s.seconds() / (60 * s.duration())" />
            </svg>
            <div class="eyebrow">{{ s.reviewing() ? 'Đúc kết' : s.running() ? 'Đang tập trung' : s.started() ? 'Tạm dừng' : 'Sẵn sàng' }}</div>
            <strong role="timer">{{ s.time() }}</strong>
          </div>
          @if (!s.reviewing()) {
            <div class="row">
              <button class="primary" (click)="s.toggle()">
                <lucide-icon [name]="s.running() ? 'pause' : 'play'" [size]="17" />
                {{ s.running() ? 'Tạm dừng' : s.started() ? 'Tiếp tục' : 'Bắt đầu học' }}
              </button>
              <button aria-label="Đặt lại đồng hồ" (click)="s.reset()"><lucide-icon name="rotate-ccw" [size]="18" /></button>
            </div>
            <button [disabled]="!s.started()" (click)="s.review()">Kết thúc phiên</button>
          } @else if (s.seconds()) {
            <button (click)="s.reviewing.set(false)">Quay lại phiên học</button>
          }
        }
      </div>
      <aside class="detail">
        @if (s.reviewing()) {
          <h4>Đúc kết cuối phiên</h4>
          <label>
            Bạn đã học được gì?
            <textarea #takeaway rows="3" [value]="s.takeaway()" (input)="s.takeaway.set(takeaway.value)"
              placeholder="Viết điều bạn nhớ nhất…" aria-describedby="demo-check"></textarea>
            <small id="demo-check">{{ s.check().charCount }}/30 ký tự · {{ s.check().distinctWordCount }}/6 từ phân biệt
              @if (!s.check().hasNoRepeatedChars || (s.check().charCount && !s.check().hasAlpha)) {
                · Hãy dùng chữ và tránh lặp ký tự.
              }
            </small>
          </label>
          <div class="ratings">
            @for (rating of ratings; track rating.label) {
              <label>{{ rating.label }}
                <select #score [value]="rating.value()" (change)="rating.value.set(+score.value)">
                  <option value="0" disabled>Chọn</option>
                  @for (n of [1,2,3,4,5]; track n) { <option [value]="n" [selected]="rating.value() === n">{{ n }} / 5</option> }
                </select>
              </label>
            }
            <label>Thời gian
              <select #enough [value]="s.enough()" (change)="s.enough.set(enough.value)">
                <option>Thiếu</option><option>Vừa đủ</option><option>Dư</option>
              </select>
            </label>
          </div>
          <button class="primary mt-auto" [disabled]="!s.check().isValid || !s.confidence()" (click)="s.finish()">Hoàn thành phiên</button>
        } @else {
          <div class="eyebrow">Bài học 04 / 05</div>
          <h4>{{ s.lessons[3].title }}</h4>
          <p>{{ s.lessons[3].goal }}</p>
          <div class="flex items-center gap-2"><lucide-icon name="book-open" [size]="17" />{{ s.lessons[3].source }}</div>
          @if (s.completed()) {
            <b>Điều đã học</b>
            <p class="wrap-anywhere">{{ s.takeaway() }}</p>
            <small>Tự tin {{ s.confidence() }}/5 · Tập trung {{ s.focus() }}/5 · Độ khó {{ s.difficulty() }}/5 · {{ s.enough() }} thời gian</small>
          } @else {
            <label>Ghi chú nhanh
              <textarea #notes rows="6" placeholder="Ghi lại ý tưởng trong lúc học…" [value]="s.notes()" (input)="s.notes.set(notes.value)"></textarea>
            </label>
          }
          <small class="mt-auto">Dữ liệu học thử chỉ hiển thị trong bản demo.</small>
        }
      </aside>
    </div>
  `,
})
export class DemoStudyComponent {
  readonly next = output<void>();
  readonly s = inject(DemoSession);
  readonly ratings = [
    { label: 'Mức tự tin', value: this.s.confidence },
    { label: 'Độ khó', value: this.s.difficulty },
    { label: 'Tập trung', value: this.s.focus },
  ];
}
