import { ChangeDetectionStrategy, Component, computed, model, signal } from '@angular/core';

@Component({
  selector: 'ff-demo-review',
  changeDetection: ChangeDetectionStrategy.OnPush,
  styleUrls: ['./demo.scss'],
  styles: [`
    .canvas { display:flex; flex-direction:column; gap:20px; }
    .metrics { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:10px; }
    .metrics div,.chart { padding:16px; border:1px solid var(--line); border-radius:16px; background:var(--paper); }
    strong { display:block; color:var(--green); font-size:26px; }
    .chart { flex:1; }
    .bars { display:flex; align-items:end; gap:10px; height:196px; }
    .bars div { flex:1; display:grid; justify-items:center; gap:6px; font-size:12px; }
    i { width:65%; max-width:64px; background:linear-gradient(var(--green), var(--surface-tint)); border-radius:7px 7px 0 0; animation:rise .55s ease-out; transform-origin:bottom; }
    @keyframes rise { from { transform:scaleY(0); } }
    .insight { background:var(--intelligence-soft); color:var(--purple); padding:16px; border-radius:14px; }
    label { display:flex; gap:10px; align-items:start; }
    input { accent-color:var(--green); margin-top:4px; }
    @media(max-width:520px) { .metrics div { padding:9px; } strong { font-size:21px; } .bars { gap:4px; } }
  `],
  template: `
    <div class="scene">
      <div class="canvas">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <h3>Nhịp học của bạn</h3>
          <div class="segment">
            <button [attr.aria-pressed]="!month()" (click)="month.set(false)">Tuần</button>
            <button [attr.aria-pressed]="month()" (click)="month.set(true)">Tháng</button>
          </div>
        </div>
        <div class="metrics">
          <div><small>Phút học</small><strong>{{ total() }}</strong></div>
          <div><small>Kiểm tra đạt</small><strong>{{ month() ? '4/5' : '1/1' }}</strong></div>
          <div><small>{{ month() ? 'Giữ cam kết' : 'Đạt kế hoạch' }}</small><strong>{{ month() ? '75%' : '88%' }}</strong></div>
        </div>
        <div class="chart">
          <b>Thời gian thực học · phút</b>
          <div class="bars">
            @for (value of series(); track $index; let i = $index) {
              <div>{{ value }}<i [style.height.px]="value / (month() ? 210 : 90) * 132"></i>
                <small>{{ month() ? 'Tuần ' + (i + 1) : i === 6 ? 'CN' : 'T' + (i + 2) }}</small>
              </div>
            }
          </div>
        </div>
        <small>Dữ liệu mẫu · {{ month() ? '4 tuần trong tháng' : 'Tuần 4 · 210/240 phút dự kiến' }}</small>
      </div>
      <aside class="detail">
        <div class="eyebrow">Đánh giá {{ month() ? 'tháng' : 'tuần' }}</div>
        <h4>{{ month() ? 'Thêm 3 khái niệm thành thạo' : 'Còn thiếu 30 phút học' }}</h4>
        <p>{{ month() ? 'Thời gian học tăng từ 120 lên 210 phút mỗi tuần. Bạn giữ được 3 trong 4 cam kết tuần.' : 'Hai phiên đầu tuần đã hoàn thành. Phiên thứ 6 kết thúc sớm hơn dự kiến.' }}</p>
        <div class="insight"><b>Gợi ý từ AI</b><div class="mt-2">{{ month() ? 'Dành một phiên mỗi tuần để kiểm tra lại phần kiến thức còn yếu.' : 'Thử chia 30 phút còn lại thành hai phiên ngắn để ôn tập.' }}</div></div>
        @if (!month()) {
          <label><input #commit type="checkbox" [checked]="committed()" (change)="committed.set(commit.checked)" />Tôi sẽ ôn tập hai phiên 15 phút vào tuần tới.</label>
          <button class="primary mt-auto" (click)="month.set(true)">Xem đánh giá tháng</button>
        } @else {
          <button class="primary mt-auto" (click)="month.set(false)">Xem lại tuần gần nhất</button>
        }
      </aside>
    </div>
  `,
})
export class DemoReviewComponent {
  readonly month = model(false);
  readonly committed = signal(false);
  readonly series = computed(() => this.month() ? [120, 165, 180, 210] : [60, 0, 90, 0, 60, 0, 0]);
  readonly total = computed(() => this.series().reduce((sum, value) => sum + value, 0));
}
